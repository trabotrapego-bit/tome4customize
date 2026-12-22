"""Read public evidence only. The two original reports remain the historical baseline."""
import csv
import json
import re
from hud import ROOT
from telemetry import Attempt, CLOCK, clean, rates

BASE = ROOT / "docs/vanilla"
FIRST = BASE / "2026-12-17-rowan"
SECOND = BASE / "2026-12-17-rowan-02"
LINDEN = BASE / "2026-12-18-linden"
ALDER = BASE / "2026-12-20-alder"
EXPLORATION = {(3, "Linden"): LINDEN, (4, "Alder"): ALDER}
ARCHIVES = (FIRST, SECOND)
PAUSED = SECOND / "02-public.jsonl"
IMAGES = {"/proof/1": FIRST / "01-death.png", "/proof/2": SECOND / "02-paused.png",
          "/proof/3": LINDEN / "03-winner.png"}
# Last byte of the already archived, closed te4_log. Do not count this file twice.
OFFSET = 10753193
DIGEST = "66af61f704116993e3b38704bf03a2f5dc5a10712de37929e8cf3b6baecfaa4f"
CARD_CUTOFF = 1797523333605007700


def reviewed(path=LINDEN / "verified.txt"):
    """Transcriptions of public target screenshots. Never read by the live client."""
    result = {}
    if path.exists():
        for line in path.read_text("utf-8-sig").splitlines():
            if line.strip():
                key, lv, rank, hp, pct, name = line.split(" ", 5)
                result[key + ".png"] = [int(lv), rank, name, int(hp), int(pct)]
    return result


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def replay(path=PAUSED):
    """Line-oriented input for offline reproduction. Never attached to the live channel."""
    with path.open(encoding="utf-8") as f:
        for line in f:
            kind, val = json.loads(line)
            if kind not in ("msg", "zone", "clock") or not isinstance(val, str) or not val or clean(val) != val:
                raise ValueError("Invalid public event")
            if kind == "clock" and not CLOCK.fullmatch("The time is " + val + "."):
                raise ValueError("Invalid game clock")
            yield kind, val


def archive(number):
    folder = ARCHIVES[number - 1]
    run = Attempt(number)
    if number == 1:
        for s in (folder / "events.txt").read_text(encoding="utf-8").splitlines():
            if s.startswith("----- "):
                run.emit("zone", s[6:-6])
            elif m := re.fullmatch(r"(\d+)  (.+)", s):
                run.count = int(m[1]) - 1
                run.emit("msg", clean(m[2]))
        run.dead = True
    else:
        for event in replay():
            run.emit(*event)
        run.emit("hud", dict(name="Rowan", level=1, xp=74, life=[110, 110],
                             stamina=[100, 100], ammo=[22, 22], zone="Trollmire (1)"))
    run.split()
    # The first run includes reviewed exclusions, including calibration and travel.
    for row in table(folder / "output-by-level.csv"):
        lv = int(row["玩家等级"])
        run.levels[lv] = rates(lv, int(row["战斗计时日历秒"] or 0), int(row["计时总伤害"] or 0))
    for row in table(folder / "enemy-observations.csv"):
        run.samples.append([int(row["消息邻近序号"]), row["区域"], int(row["敌人等级"]),
                            row["位阶"], row["单位"], int(row["面板当前生命"]),
                            int(row["面板百分比"]), row["纳入满血统计"] == "是"])
    return run
