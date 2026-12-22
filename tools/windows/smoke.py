"""Windows UI smoke test, using real window messages and a new, isolated save."""
import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import zipfile

from run import WORK, start

USER = ct.WinDLL("user32", use_last_error=True)
USER.SetProcessDPIAware()
NAME = "OverhaulTest"
CHAR_DIR = Path("home/T-Engine/4.0/tome/save") / NAME.lower()
SAVE_DONE = "[SAVEFILE PIPE] on end\tsaveWorld_md5"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def game_window(proc):
    matches = []

    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        pid, rect = wt.DWORD(), wt.RECT()
        USER.GetWindowThreadProcessId(hwnd, ct.byref(pid))
        USER.GetClientRect(hwnd, ct.byref(rect))
        if (pid.value == proc.pid and USER.IsWindowVisible(hwnd)
                and (rect.right, rect.bottom) == (1280, 800)):
            matches.append(hwnd)
        return True

    USER.EnumWindows(visit, 0)
    check(len(matches) == 1, "Expected one 1280x800 client window for the test process")
    return matches[0]


class Game:
    def __init__(self, folder, new):
        self.folder = folder
        self.log_path = folder / "te4_log.txt"
        args = ["-Mtome", "-u" + NAME]
        if new:
            self.mouse_birth = os.environ.get("TOME_MOUSE_BIRTH") == "1"
            flags = "-Eno_birth_popup=true;combat_tests=true"
            args += ["-n", flags if self.mouse_birth else flags + ";scripted_birth=true"]
        self.proc = start(folder, args, testing=True)

    def log(self):
        text = self.log_path.read_text(encoding="utf-8", errors="replace") if self.log_path.exists() else ""
        check(not re.search(r"Lua Error:|PANIC:|^ERROR:", text, re.M), "Engine exception in " + str(self.log_path))
        return text

    def wait(self, marker, after=0, timeout=90):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            check(self.proc.poll() is None, f"Early exit: {self.proc.returncode}")
            if marker in self.log()[after:]:
                return
            time.sleep(0.25)
        raise TimeoutError("Timed out waiting for " + marker)

    def ready(self):
        self.wait("Command line: \t-u" + NAME)
        check("LuaJIT 2.0.2" in self.log() and "booting module version\ttome-1.7.6" in self.log(),
              "Unexpected engine or game version")
        time.sleep(2.5)
        self.hwnd = game_window(self.proc)

    def send(self, message, key, data):
        # Never send global keyboard or pointer input.
        owner = wt.DWORD()
        USER.GetWindowThreadProcessId(self.hwnd, ct.byref(owner))
        check(self.proc.poll() is None and owner.value == self.proc.pid, "Test window closed")
        check(USER.PostMessageW(self.hwnd, message, key, data), "Could not post test event")

    def key(self, vk, down=True, up=True):
        scan = USER.MapVirtualKeyW(vk, 0) | (256 if vk in (35, 37, 38, 39, 40) else 0)
        data = 1 | (scan << 16)
        if down:
            self.send(0x100, vk, data)
            time.sleep(0.13)
        if up:
            self.send(0x101, vk, data | 0xC0000000)
            time.sleep(0.6)

    def select(self, x, y):
        self.send(0x200, 0, (y << 16) | x)  # WM_MOUSEMOVE selects the row.
        time.sleep(0.9)
        self.key(13)

    def create(self):
        # Windows 1280x800, stock English UI. Human, Cornac, Warrior, Berserker, Play.
        if self.mouse_birth:
            for x, y in [(180, 237), (185, 289), (462, 237), (462, 264), (191, 672)]:
                self.select(x, y)
        self.wait("[PLAYER BIRTH] resolved!", timeout=45)
        self.wait("[OH TEST] PASS", timeout=30)
        self.wait("on end\tsaveEntity_md5", timeout=30)
        time.sleep(1)

    def panels(self):
        # Shift state in SDL depends on the physical keyboard. Test that chord
        # through engine.KeyBind against a known visible unit, never global input.
        check("[OH TEST] cursor sheet" in self.log(), "Target inspection failed")
        offset = len(self.log())
        self.key(67)
        self.wait("[OH TEST] key C", offset, timeout=8)
        self.key(9)
        self.key(27)

    def save(self):
        offset = len(self.log())
        self.key(17, up=False)
        self.key(83)
        self.key(17, down=False)
        self.wait(SAVE_DONE, offset, timeout=25)
        for kind in ("game", "world"):
            check(re.search(r"checked validity of type\s+" + kind + r"\s+=>\s+all fine",
                            self.log()[offset:]), "Save validation failed: " + kind)
        return state(self.folder)

    def exit_game(self, label):
        self.key(27)
        self.key(35)  # End selects Exit Game regardless of the menu row height.
        self.key(13)
        self.key(13, up=False)  # The game can close before a key-up would arrive.
        check(self.proc.wait(timeout=20) == 0, "Game exited with an error")
        text = self.log()
        check("Thanks for having fun!" in text, "Incomplete shutdown")
        self.log_path.replace(self.folder / (label + ".log"))
        # Record the upstream shutdown warning only after a completed save.
        warnings = re.findall(r"\[COROUTINE\] error[^\n]*", text)
        if warnings:
            check(len(warnings) == 1 and "cannot resume dead coroutine" in warnings[0]
                  and 0 <= text.rfind(SAVE_DONE) < text.rfind(warnings[0]) < text.rfind("Cleaning up!")
                  and "[COROUTINE] dead\tsavefilepipe" in text.split(warnings[0])[-1],
                  "Unexpected coroutine error: " + str(warnings))
            print("Shutdown warning:", warnings[0])
        return warnings


def state(folder):
    directory = folder / CHAR_DIR
    meta = (directory / "desc.lua").read_text(encoding="utf-8")
    check('name = "' + NAME + '"' in meta and "cheat = false" in meta and "Cornac Berserker" in meta,
          "Unexpected character or cheat flag")
    check('combat_rules = "poe2-v2"' in meta, "Wrong combat save version")
    with zipfile.ZipFile(directory / "game.teag") as archive:
        check(archive.testzip() is None, "Game save failed CRC")
        main = archive.read("main").decode("latin1")

        def obj(field):
            name = re.search(r'^d\["' + field + r'''"\]=loadObject\('([^']+)'\)''', main, re.M)
            return archive.read(name.group(1)).decode("latin1")

        player, level, zone = obj("player"), obj("level"), obj("zone")
        result = {}
        # Follow only the test player's own serialised counters. Lua can
        # change table key order between the first run and the reload.
        for table, entry, key, label in (("oh_control", "silence", "value", "silence_progress"),
                                         ("oh_control", "silence", "idle", "silence_idle"),
                                         ("tmp", "EFF_OFFBALANCE", "dur", "cross_tier_turns")):
            section = player.split(f'd["{table}"]={{', 1)
            check(len(section) == 2, "Missing player " + table)
            record = section[1].split("\nd[", 1)[0]
            item = record.split(f'["{entry}"]={{', 1)
            check(len(item) == 2, "Missing player " + entry)
            match = re.search(r'\["' + key + r'"\]=([\d.]+),', item[1].split("\n}\n", 1)[0])
            check(match, "Missing " + label)
            result[label] = float(match[1])
        for record, field, key in [(main, "turn", "turn"), (player, "x", "x"), (player, "y", "y"),
                                   (player, "life", "life"), (player, "level", "level"),
                                   (level, "level", "depth"), (zone, "short_name", "zone")]:
            value = re.search(r'^d\["' + field + r'"\]=([^\r\n]+)', record, re.M)
            check(value, "Missing " + field)
            result[key] = json.loads(value.group(1))
    with zipfile.ZipFile(directory.parent / "world.teaw") as world:
        check(world.testzip() is None, "World save failed CRC")
    print("Verified:", result, flush=True)
    return result


def verify_legacy_save(folder, version):
    # Only copy the just-created synthetic character into a new, empty test home.
    legacy = folder / (version or "unversioned")
    destination = legacy / CHAR_DIR
    shutil.copytree(folder / CHAR_DIR, destination)
    meta = destination / "desc.lua"
    marker = f'combat_rules = "{version}"'.encode() if version else b""
    data = meta.read_bytes().replace(b'combat_rules = "poe2-v2"', marker)
    check(b"poe2-v2" not in data and (marker in data if version else b"combat_rules" not in data),
          "Legacy fixture setup failed")
    meta.write_bytes(data)

    def digest():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in destination.iterdir() if p.is_file()}

    before = digest()
    attempt = Game(legacy, new=False)
    try:
        attempt.wait("[MODULE] incompatible combat rules, preserving save", timeout=45)
    finally:
        if attempt.proc.poll() is None:
            attempt.proc.terminate()
            attempt.proc.wait(timeout=10)
    check(digest() == before, "Unversioned save changed")
    print("PASS:", version or "unversioned", "save refused, SHA-256 unchanged", flush=True)
    return True


def main():
    tests = WORK / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    folder = tests / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir()  # Never reuse a save directory, including on a retry.
    result = {"player": NAME, "warnings": []}
    game = Game(folder, new=True)
    try:
        game.ready()
        game.create()
        game.panels()
        result["initial"] = game.save()
        for vk in (39, 39, 38, 101):  # Right, right, up, wait.
            game.key(vk)
        saved = result["saved"] = game.save()
        check(saved["turn"] > result["initial"]["turn"], "Player input did not advance time")
        result["warnings"].extend(game.exit_game("new-game"))
        game = Game(folder, new=False)
        game.ready()
        loaded = result["loaded"] = game.save()
        check(saved["silence_progress"] > 0 and saved["cross_tier_turns"] > 0,
              "Missing pre-reload status fixture")
        check(loaded == saved, "Saved and reloaded states differ")
        game.key(101)  # Numpad 5 waits one more turn.
        continued = result["continued"] = game.save()
        check(continued["cross_tier_turns"] < loaded["cross_tier_turns"] and
              continued["silence_idle"] > loaded["silence_idle"], "Ailments stopped ticking after reload")
        check(continued["turn"] > saved["turn"], "Input stopped after load")
        result["warnings"].extend(game.exit_game("reload"))
        result["unversioned_preserved"] = verify_legacy_save(folder, None)
        result["v1_preserved"] = verify_legacy_save(folder, "poe2-v1")
        result["passed"] = True
    finally:
        if game.proc.poll() is None:
            game.proc.terminate()  # Only our test process, with its own temporary profile.
            game.proc.wait(timeout=10)
        (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("PASS: created, played, saved and reloaded. Test data:", folder)


if __name__ == "__main__":
    main()
