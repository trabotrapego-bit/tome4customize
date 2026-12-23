"""Prepare an opt-in LuaJIT 2.1 candidate; never modify the stock VM."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "https://github.com/LuaJIT/LuaJIT.git"
COMMIT = "b82d612fe6d4d9901e63cb9fb9d7ddd201b03180"
DEST = ROOT / ".linux/luajit21"
PATCH = ROOT / "overhaul/cmake/luajit21-te4.patch"


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True)


def main():
    if not DEST.exists():
        DEST.mkdir(parents=True)
        run("git", "init", cwd=DEST)
        run("git", "remote", "add", "origin", UPSTREAM, cwd=DEST)
        run("git", "fetch", "--depth=1", "origin", COMMIT, cwd=DEST)
        run("git", "checkout", "--detach", "FETCH_HEAD", cwd=DEST)
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=DEST, text=True).strip()
    if actual != COMMIT:
        raise RuntimeError(f"Unexpected LuaJIT commit {actual}")
    # Idempotent: accept exactly the already applied patch, reject other
    # incompatible source edits rather than resetting an existing checkout.
    if subprocess.run(["git", "apply", "--reverse", "--check", str(PATCH)], cwd=DEST,
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        run("git", "apply", "--check", str(PATCH), cwd=DEST)
        run("git", "apply", str(PATCH), cwd=DEST)
    run("make", "-C", str(DEST / "src"), "-j4", "BUILDMODE=static",
        "XCFLAGS=-I" + str(ROOT / "overhaul/src/physfs"), "libluajit.a")
    print(f"LuaJIT candidate prepared: {DEST}")


if __name__ == "__main__":
    main()
