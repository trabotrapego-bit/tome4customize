"""Launch the local executable, isolating logs, saves and configuration per profile."""
import os
import subprocess
import sys

from build import BIN, TARGET, WORK


def start(folder, args=(), testing=False):
    if not TARGET.is_file():
        raise SystemExit("Missing t-engine.exe. Run tools/windows/build.py first.")
    folder = folder.resolve()
    if not folder.is_relative_to(WORK):
        raise ValueError("A dedicated folder under .win is required")
    home = folder / "home"
    settings = home / "T-Engine" / "4.0" / "settings"
    settings.mkdir(exist_ok=True, parents=True)
    defaults = {
        "resolution.cfg": "window.size = '1280x800 Windowed'",
        "disable_all_connectivity.cfg": "disable_all_connectivity = true",
    }
    for name, text in defaults.items():
        cfg = settings / name
        if not cfg.exists():
            cfg.write_text(text + "\n", encoding="utf-8")
    env = os.environ.copy()
    env["PATH"] = str(BIN) + os.pathsep + env["PATH"]
    # Windows terminates the process in main.c before closing the buffered log.
    command = [str(TARGET), "--home", str(home), "--no-steam", "--no-web", "--flush-stdout"]
    if testing:
        command += ["--xpos", "40", "--ypos", "60"]
    command.extend(args)
    # Do not inherit the user's retail installation as the game's working directory.
    with (folder / "stderr.log").open("wb") as stderr:
        proc = subprocess.Popen(command, cwd=folder, env=env, stderr=stderr)
    print(f"ToME process {proc.pid}, log: {folder / 'te4_log.txt'}", flush=True)
    return proc


if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit("Usage: py -3.13 tools/windows/run.py")
    sys.exit(start(WORK / "play-poe2-v2").wait())
