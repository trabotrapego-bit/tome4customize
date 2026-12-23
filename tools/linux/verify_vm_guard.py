from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import shutil
import tempfile
from smoke import ROOT, EXE, NAME, run_game


def hashes(home):
    return {str(f.relative_to(home)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in (home / ".t-engine/4.0/tome/save").rglob("*") if f.is_file()}


def check(source, target_exe, work, unmarked=False):
    folder = Path(tempfile.mkdtemp(prefix="cross-vm-", dir=work))
    home = folder / "home"
    shutil.copytree(source / "home", home)
    if unmarked:
        desc = home / ".t-engine/4.0/tome/save" / NAME.lower() / "desc.lua"
        lines = desc.read_bytes().splitlines(keepends=True)
        desc.write_bytes(b"".join(line for line in lines if not line.startswith(b"save_bytecode_version = ")))
    before = hashes(home)
    assert before, "Fixture contains no saves"
    marker = "[MODULE] incompatible Lua bytecode version, preserving save"
    elapsed = run_game(folder, [], "guard.log", 120, lambda text: marker in text, exe=target_exe)
    assert hashes(home) == before, "Guard modified a save on disk"
    print(f"PASS {source.name}{' (unmarked)' if unmarked else ''} -> {target_exe.name}: {elapsed} seconds, {len(before)} files unchanged", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("legacy_fixture", type=Path)
    parser.add_argument("jit21_fixture", type=Path)
    args = parser.parse_args()
    work = ROOT / ".linux/tests"
    check(args.legacy_fixture.resolve(), EXE.with_name("t-engine-luajit21"), work)
    check(args.jit21_fixture.resolve(), EXE, work)
    check(args.legacy_fixture.resolve(), EXE.with_name("t-engine-luajit21"), work, unmarked=True)
