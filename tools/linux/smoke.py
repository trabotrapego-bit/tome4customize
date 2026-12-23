from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "overhaul/bin/Debug/t-engine"
NAME = "CloudModernTest"
FATAL = re.compile(r"Lua Error:|PANIC:|^ERROR:", re.M)


def read_log(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def run_game(folder, args, log_name, timeout, wait_for=None, exe=EXE):
    env = os.environ.copy()
    env.setdefault("SDL_VIDEODRIVER", "offscreen")
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    env.setdefault("ALSOFT_DRIVERS", "null")
    env["XDG_CACHE_HOME"] = str(folder / "cache")
    path = folder / log_name
    command = [str(exe), "--home", str(folder / "home"), "--no-steam",
               "--no-web", "--flush-stdout", "-Mtome", "-u" + NAME, *args]
    started = time.monotonic()
    with path.open("wb") as output:
        proc = subprocess.Popen(command, cwd=folder, env=env, stdout=output,
                                stderr=subprocess.STDOUT)
        try:
            end = started + timeout
            while time.monotonic() < end:
                text = read_log(path)
                if FATAL.search(text):
                    raise RuntimeError(f"Game error; see {path}")
                if wait_for and wait_for(text):
                    return round(time.monotonic() - started, 3)
                if proc.poll() is not None:
                    if proc.returncode != 0 or wait_for:
                        raise RuntimeError(f"Early exit {proc.returncode}; see {path}")
                    return round(time.monotonic() - started, 3)
                time.sleep(0.25)
            raise TimeoutError(f"Timeout; see {path}")
        finally:
            if proc.poll() is None:
                # A successful reload is deliberately read-only. Terminate
                # only the isolated test process after the load marker.
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--packed-particle", action="store_true")
    parser.add_argument("--rng-isolation-density", type=int, choices=[25, 100])
    ns = parser.parse_args()
    ns.exe = ns.exe.resolve()
    if not ns.exe.is_file():
        raise SystemExit("Build the Linux executable first.")
    work = ROOT / ".linux/tests"
    work.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="smoke-", dir=work))
    print(f"Test directory: {folder}", flush=True)
    settings = folder / "home/.t-engine/4.0/settings"
    settings.mkdir(parents=True)
    (settings / "resolution.cfg").write_text("window.size = '1280x800 Windowed'\n")
    (settings / "disable_all_connectivity.cfg").write_text("disable_all_connectivity = true\n")
    (settings / "offline.cfg").write_text("audio.enable = false\ntome = tome or {}\ntome.upload_charsheet = false\nallow_online_events = false\n")
    if ns.rng_isolation_density is not None:
        (settings / "particles_density.cfg").write_text(f"particles_density = {ns.rng_isolation_density}\n")
    # The engine parses -E as Lua assignments. Quote the existing hook's script.
    hook = "game:onTickEnd(function() game:saveGame() savefile_pipe:forceWait() core.game.exit_engine() end)"
    if ns.packed_particle:
        # Let the real particle worker initialize and emit, rather than
        # treating script compilation alone as integration success.
        hook = """local function finish() game:saveGame() savefile_pipe:forceWait() core.game.exit_engine() end
local m=game.level.map
local e=m:particleEmitter(game.player.x,game.player.y,1,'bolt_light',{})
local started=core.game.getTime()
local function probe()
  local initialized,packed,live,slots=e.ps:stats()
  if initialized and live>0 then
    assert(packed and slots==180,'wrong live particle ABI or density')
    print('[OH PARTICLE] packed worker PASS',live,slots)
    m:removeParticleEmitter(e)
    e:dieDisplay()
    game:onTickEnd(finish)
  elseif core.game.getTime()-started>10000 then error('packed particle worker timeout')
  else game:onTickEnd(probe) end
end
game:onTickEnd(probe)"""
    if ns.rng_isolation_density is not None:
        hook = (Path(__file__).parent / "particle_rng_probe.lua").read_text()
    extra = "-Eno_birth_popup=true;combat_tests=true;scripted_birth=true;birth_done_script=" + json.dumps(hook)
    new_time = run_game(folder, ["-n", extra], "new.log", ns.timeout, exe=ns.exe)
    text = read_log(folder / "new.log")
    assert "[OH TEST] PASS" in text and "[PLAYER BIRTH] resolved!" in text, "Combat or birth regression failed."
    if ns.packed_particle:
        assert re.search(r"^\[OH PARTICLE\] packed worker PASS\s+\d+\s+180", text, re.M), "Packed particle worker regression failed."
    if ns.rng_isolation_density is not None:
        d = ns.rng_isolation_density
        assert "[OH RNG] nested visual and error restoration PASS" in text
        assert re.search(rf"^\[OH RNG\] real emitter definitions PASS\s+{d}$", text, re.M)
        assert re.search(rf"^\[OH RNG\] worker paths PASS\s+{d}\s+\d+\s+12\s+12\s+12", text, re.M)
    assert "saveWorld_md5" in text and "Thanks for having fun!" in text, "Save/quit incomplete."
    save = folder / "home/.t-engine/4.0/tome/save" / NAME.lower()
    desc = (save / "desc.lua").read_text(encoding="utf-8")
    assert "cheat = false" in desc and "poe2-v2" in desc
    archives = sorted(save.glob("*.tea*")) + [save.parent / "world.teaw"]
    assert any(p.name == "game.teag" for p in archives) and (save.parent / "world.teaw").is_file()
    for p in archives:
        with zipfile.ZipFile(p) as archive:
            assert archive.testzip() is None, f"Invalid archive: {p}"
    # The user-facing module-load marker and level display indicate the
    # save was loaded into an actual game, not merely opened as a zip.
    def loaded(log):
        return ("[MODULE LOADER] done loading module" in log
                and "Updating zone name" in log
                and "[PLAYER BIRTH] resolved!" not in log)
    reload_time = run_game(folder, [], "reload.log", ns.timeout, loaded, exe=ns.exe)
    result = {"executable": ns.exe.name, "new_seconds": new_time, "reload_seconds": reload_time,
              "combat_regression": "PASS", "save_crc": [p.name for p in archives],
              "reload": "PASS", "packed_particle": "PASS" if ns.packed_particle else "not requested"}
    if ns.rng_isolation_density is not None:
        result.update(rng_isolation="PASS", density=ns.rng_isolation_density,
                      rng_markers=[line for line in text.splitlines() if line.startswith("[OH RNG]")])
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
