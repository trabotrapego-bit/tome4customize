"""Capture an in-engine item survey. Only the disposable test process is stopped."""
from pathlib import Path
from datetime import datetime
import argparse
import sys
import time
from budget import plan, weapon_plan

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/windows"))
from run import start, WORK


def capture(count,weapons=False,prefixes=False,staves=False):
    job = WORK / "tests" / datetime.now().strftime("affix-%Y%m%d-%H%M%S-%f")
    job.mkdir(parents=True)
    subclass='Alchemist' if count==-2 else 'Archmage'
    cfg = f"no_birth_popup=true;combat_tests=true;test_class='{subclass}';affix_survey={count}"
    if count > 0:
        keys=weapon_plan() if weapons or prefixes else plan()
        if staves:
            keys=",".join(k for k in keys.split(",") if "staff" in k)
        if prefixes:
            keys=",".join(k for k in keys.split(",") if "staff" in k)
            cfg += ";staff_prefix_survey=true"
        cfg += ";affix_plan='" + keys + "'"
        if weapons or prefixes:
            cfg += ";weapon_survey=true"
    p = start(job, ["-Mtome", "-uAffixLab", "-n", "-E" + cfg], testing=True)
    logfile = job / "te4_log.txt"
    deadline = time.monotonic() + 900
    try:
        while not logfile.exists():
            if p.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("No engine log")
            time.sleep(.15)
        with logfile.open("rb") as log, (job/"survey.tsv").open("wb") as data:
            buf = b""
            while time.monotonic() < deadline:
                part = log.read(1024*1024)
                if not part:
                    if p.poll() is not None:
                        raise RuntimeError(f"Unexpected exit {p.returncode}")
                    time.sleep(.12)
                    continue
                *lines, buf = (buf + part).split(b"\n")
                for line in lines:
                    line = line.rstrip(b"\r")
                    if line.startswith((b"Lua Error:", b"PANIC:", b"ERROR:", b"[AFFIX]\tFAIL")):
                        raise RuntimeError(line.decode("utf8", "replace"))
                    if not line.startswith(b"[AFFIX]\t"):
                        continue
                    data.write(line[8:]+b"\n")
                    if line.startswith(b"[AFFIX]\tstage"):
                        print(line.decode("utf8"), flush=True)
                        data.flush()
                    if line.startswith(b"[AFFIX]\tDONE"):
                        return job / "survey.tsv"
        raise TimeoutError(logfile)
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=0, help="per stratum, 0 for catalog, -1 for single/pair enumeration, -2 for spell survey")
    parser.add_argument("--staves",action="store_true",help="native staff rolls only for the attunement comparison")
    parser.add_argument("--weapons",action="store_true",help="paired staff and mindstar pools for rank trials")
    parser.add_argument("--staff-prefixes",action="store_true",help="staff suffix pool with and without mastery/rank prefix")
    args=parser.parse_args()
    if args.staves and (args.weapons or args.staff_prefixes or args.count<=0):
        parser.error("--staves requires a positive --count and no experimental affix pool")
    print(capture(args.count,args.weapons,args.staff_prefixes,args.staves))
