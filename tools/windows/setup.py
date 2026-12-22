"""Provision a private UCRT64 toolchain. No registry or system PATH changes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".win"
CACHE = WORK / "cache"
LOCK = HERE / "msys2-lock.json"
SERVERS = ("https://repo.msys2.org/mingw/ucrt64/", "https://mirror.msys2.org/mingw/ucrt64/")


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(pair):
    name, expected = pair
    if not re.fullmatch(r"mingw-w64-ucrt-x86_64-[A-Za-z0-9_+.~-]+\.pkg\.tar\.zst", name):
        raise ValueError(name)
    path = CACHE / name
    if path.exists() and sha256(path) == expected:
        return path
    temporary = path.with_suffix(".part")
    for server in SERVERS:
        result = subprocess.run(["curl.exe", "--fail", "--silent", "--show-error", "--location",
                                 "--proto", "=https", "--connect-timeout", "12", "--max-time", "180",
                                 "--retry", "1", "--output", str(temporary), server + name])
        if result.returncode == 0 and sha256(temporary) == expected:
            temporary.replace(path)
            print("Verified", name, flush=True)
            return path
    raise RuntimeError("Download or SHA-256 check failed for " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()
    packages = json.loads(LOCK.read_text(encoding="utf-8"))
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        archives = list(pool.map(fetch, packages.items()))
    if args.download_only:
        return
    for package in archives:
        if package.name.startswith("mingw-w64-ucrt-x86_64-cc-libs-"):
            continue  # Dependency-only metapackage.
        subprocess.run(["tar.exe", "-xf", str(package), "-C", str(WORK), "ucrt64"], check=True)
    for tool in ("gcc", "g++", "ninja"):
        subprocess.run([str(WORK / "ucrt64" / "bin" / (tool + ".exe")), "--version"], check=True)
    (WORK / "toolchain.sha256").write_text(sha256(LOCK), encoding="ascii")
    print("Ready:", WORK / "ucrt64")


if __name__ == "__main__":
    main()
