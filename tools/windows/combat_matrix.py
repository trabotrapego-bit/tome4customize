"""Test-only profiles. The normal save/reload path is verified separately in smoke.py."""
from datetime import datetime
import json
import struct
import sys
from smoke import WORK, Game, check
from run import start
from build import FONTIN

CASES = {
    "Berserker": ("1280x800", "Minimalist", "zh_hans"),
    "Archer": ("1920x1080", "Classic", "en_US"),
    "Archmage": ("1280x800", "Classic", "zh_hans"),
    "Solipsist": ("1920x1080", "Minimalist", "en_US"),
    "Summoner": ("1280x800", "Minimalist", "en_US"),
}

SHOTS = (
    "general", "attack", "defence", "talents", "equipment", "hover", "hover-skill",
    "hover-empty", "defence-active", "status-hover", "status-detail", "map-stack",
    "unit-detail", "ailments", "ailment-detail", "self", "skill", "skill-detail", "hud", "log", "hazards",
    "hazards-detail", "item", "compare", "compare-detail", "store", "inventory",
    "locked", "scroll", "scaled", "floor",
)


def run_case(root, name):
    size, hud, locale = CASES[name]
    folder = root / name
    settings = folder / "home/T-Engine/4.0/settings"
    settings.mkdir(parents=True)
    (settings / "resolution.cfg").write_text(f"window.size = '{size} Windowed'\n")
    (settings / "tome.uiset_mode.cfg").write_text(f"tome.uiset_mode = '{hud}'\n")
    (settings / "tome.combat_trace.cfg").write_text("tome.combat_trace = true\n")
    if locale == "zh_hans":
        (settings / "locale.cfg").write_text("locale = 'zh_hans'\n")
    g = Game.__new__(Game)
    g.folder = folder
    g.log_path = folder / "te4_log.txt"
    g.proc = start(folder, ["-Mtome", "-uMatrix" + name, "-n",
                            "-Eno_birth_popup=true;combat_tests=true;test_class='" + name + "'"], testing=True)
    try:
        g.wait("[OH TEST] PASS", timeout=75)
        log = g.log()
        lines = [v for v in log.splitlines() if v.startswith(("[OH TEST]", "[OH BALANCE]"))]
        print(*lines, sep="\n", flush=True)
        check("[OH TEST] character\t"+name in log, "Wrong subclass")
        check("[OH TEST] UI\t"+size.replace("x","\t")+"\t"+hud+"\t"+locale in log, "Unexpected resolution, HUD or locale")
        shots = {p.stem: p for p in folder.rglob("oh-*.png")}
        check("[OH TEST] v2 marked hits" in log, "Missing ailment integration regression")
        check("[OH TEST] status hover" in log, "Missing effect and sustained talent hover checks")
        check("[OH TEST] buildup icons\t12\t" in log, "Missing multi-row control buildup check")
        check("[OH TEST] tooltip\t" in log and "[OH TEST] font fallback and scaling" in log,
              "Missing expanded tooltip, input and font checks")
        if all(p.is_file() for p in FONTIN):
            check("[OH TEST] tooltip\ttrue\ttrue" in log, "Missing embedded Fontin or Noto")
        for screen in SHOTS:
            path = shots.get("oh-"+screen)
            check(path is not None, "Missing screenshot " + screen)
            with path.open("rb") as stream:
                header = stream.read(24)
            check(header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:24]) == tuple(map(int, size.split("x"))),
                  "Invalid size for " + screen)
        check("[OVERHAUL]" in log, "Missing combat trace")
        return lines
    finally:
        # No progress to save in this disposable in-memory test scenario.
        if g.proc.poll() is None:
            g.proc.terminate()
            g.proc.wait(timeout=10)


def main():
    root = WORK / "tests" / datetime.now().strftime("matrix-%Y%m%d-%H%M%S-%f")
    results = {}
    for name in sys.argv[1:] or CASES:
        results[name] = run_case(root, name)
        (root / "result.json").write_text(json.dumps(results, indent=2)+"\n")
    print("PASS", root)


if __name__ == "__main__":
    main()
