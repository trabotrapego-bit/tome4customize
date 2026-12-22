"""Compare the original 1.7.6 release (including nested packages) to overhaul/."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import zipfile

from build import ROOT, SOURCE, WORK

ORIGINAL = ROOT / "original" / "t-engine4-src-1.7.6"
LUA = ROOT / "original" / "lua-1.7.6"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def expected_files():
    hashes = {}
    for p in ORIGINAL.rglob("*"):
        if not p.is_file():
            continue
        key = p.relative_to(ORIGINAL)
        if p.suffix == ".teae":
            target = key.parent / "default"
        elif p.suffix == ".team":
            target = key.parent / ("boot" if p.name.startswith("boot-") else "tome")
        elif p.suffix == ".teaa":
            target = key.with_suffix("")
        else:
            hashes[key] = digest(p)
            continue
        with zipfile.ZipFile(p) as z:
            for member in z.infolist():
                if member.is_dir():
                    continue
                n = member.filename
                if p.suffix == ".team":
                    n = n.removeprefix("mod/")
                hashes[target / n] = hashlib.sha256(z.read(member)).hexdigest()
    if len(hashes) != 28527:
        raise RuntimeError("Unexpected reference tree, expected 28,527 files from ToME 1.7.6")
    return hashes


def main():
    expected = expected_files()
    paths = {Path(d) / f for d, _, files in SOURCE.walk() for f in files}
    paths = {p.relative_to(SOURCE) for p in paths if not p.is_relative_to(SOURCE / "bin")}
    issues = {"missing": sorted(str(p) for p in expected.keys() - paths),
              "extra": sorted(str(p) for p in paths - expected.keys()),
              "changed": [], "lua_reference_changed": []}
    lua_files = [p for p in expected if p.suffix == ".lua"]

    def check(p):
        if p in paths and digest(SOURCE / p) != expected[p]:
            issues["changed"].append(str(p))
        if p.suffix == ".lua" and (not (LUA / p).is_file() or digest(LUA / p) != expected[p]):
            issues["lua_reference_changed"].append(str(p))

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(check, expected))
    result = {"files": len(expected), "lua": len(lua_files), **issues}
    WORK.mkdir(exist_ok=True)
    report = WORK / "verify.json"
    report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"SHA-256 checked {len(expected)} files and {len(lua_files)} Lua references. See {report}")
    if any(issues.values()):
        for issue, files in issues.items():
            if files:
                print(issue, len(files), files[:10])
        return 1
    print("PASS: identical to the 1.7.6 no-music release, excluding generated bin/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
