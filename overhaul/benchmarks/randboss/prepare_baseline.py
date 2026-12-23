"""Apply the pinned compatibility/measurement adapter to the original GitHub engine.

The adapter is deliberately versioned instead of copying future development
files: the original legacy particle generator and shared RNG are retained.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[3]
BASE="1db31a2b937472877cd4e6c4a61b15d57586bc02"
PATCH=Path(__file__).with_name("baseline-adapter.patch")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("destination",type=Path)
    args=ap.parse_args()
    dest=args.destination.resolve()
    if dest==ROOT: ap.error("baseline must be a separate worktree")
    if not dest.exists():
        subprocess.run(["git","worktree","add","--detach",str(dest),BASE],cwd=ROOT,check=True)
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=dest,text=True).strip()!=BASE:
        ap.error("destination must be at the original GitHub base commit")
    git=["git","apply","--unidiff-zero"]
    reverse=subprocess.run([*git,"--reverse","--check",str(PATCH)],cwd=dest,capture_output=True)
    if reverse.returncode==0:
        print("Pinned baseline adapter already applied:",dest)
    else:
        subprocess.run([*git,"--check",str(PATCH)],cwd=dest,check=True)
        subprocess.run([*git,str(PATCH)],cwd=dest,check=True)
        print("Prepared pinned baseline:",dest,BASE)
    # Refuse stale or contaminated source trees even when the reverse patch
    # would apply. Intent-to-add lets git diff include the adapter's new files.
    new_files=[line[6:] for line in PATCH.read_text().splitlines() if line.startswith("+++ b/")]
    new_files=[rel for rel in new_files if subprocess.run(
        ["git","cat-file","-e",BASE+":"+rel],cwd=dest,capture_output=True).returncode!=0]
    if new_files:
        subprocess.run(["git","add","-N","--",*new_files],cwd=dest,check=True)
    actual=subprocess.check_output(["git","diff","--binary","--unified=0","HEAD","--","overhaul"],cwd=dest)
    if actual != PATCH.read_bytes():
        ap.error("baseline source differs from the pinned adapter")
    unexpected=subprocess.check_output(["git","ls-files","--others","--exclude-standard","--","overhaul"],cwd=dest,text=True).strip()
    if unexpected:
        ap.error("unexpected untracked baseline source: "+unexpected)

if __name__=="__main__": main()
