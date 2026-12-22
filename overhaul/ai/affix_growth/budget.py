"""Extract only loot opportunities, never original rolls, from two local replays."""
from pathlib import Path
from collections import Counter
import csv
import json
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
DEST = ROOT / "docs/overhaul/2026-12-21-affix-growth"
ROUTES = {
    "Iris": ("vanilla-iris", "08a2ff6194db432db24f1d28abb757a2"),
    "Rowan": ("nightmare-rowan", "6cfbbc9cd5ac4328a5595ef977148168"),
}
LEVELS = (3, 12, 20, 27, 36, 46)
SLOTS = dict(staff="staff", longbow="longbow", arrow="arrow", cloth="body", light="body",
             hat="head", cap="head", gloves="hands", boots="feet", amulet="neck", ring="ring",
             cloak="cloak", belt="belt", lite="lite", digger="tool", wand="tool", torque="tool", totem="tool")


def family(item):
    sub, name = item["subtype"], item["name"]
    if sub == "head":
        return "hat" if "wizard hat" in name else "cap" if "leather cap" in name else None
    if sub == "feet":
        return "boots" if "leather boots" in name else None
    if sub == "hands":
        return "gloves" if "leather gloves" in name else None
    return sub if sub in SLOTS else None


def collect():
    DEST.mkdir(parents=True, exist_ok=True)
    budget = Counter()
    for name, (directory, run) in ROUTES.items():
        path = ROOT / ".win/ai" / directory / "battle.sqlite3"
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        counts = Counter()
        for lvl, data in db.execute("SELECT level,data FROM events WHERE run=? AND kind='pickup' ORDER BY id", (run,)):
            item = json.loads(data)["item"]
            typ = family(item)
            if lvl > 48:
                counts["past gate"] += 1
            elif not typ:
                counts["outside families"] += 1
            elif item["quality"] == "unique" and not item.get("affixes"):
                counts["named"] += 1
            else:
                stage = next(i+1 for i,v in enumerate(LEVELS) if lvl <= v or i == 5)
                q = dict(normal="b", ego="e", rare="r", unique="a")[item["quality"]]
                budget[name, stage, typ, item["tier"], q] += 1
                counts[q] += 1
        print(name, sum(counts.values()), counts)
        if name=="Iris":
            # An independent comparison only. Do not mix these original item stats into the roll pools.
            profiles(db,run)
        db.close()
    with (DEST / "budget.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["route","stage","family","tier","quality","count"])
        for key, n in sorted(budget.items()):
            out.writerow([*key, n])


def profiles(db, run):
    with (DEST / "iris.csv").open("w",encoding="utf8",newline="") as f:
        out=csv.writer(f)
        out.writerow(["id","level","worn","light","arcane","crit","power","bolt","thrust","chain","shock","tempest","keen"])
        for lv in [3,12,20,27,36,43]:
            event,data=db.execute("""SELECT id,data FROM events WHERE run=? AND kind='profile'
                AND level=? AND json_extract(data,'$.unit')='player' ORDER BY id DESC LIMIT 1""",(run,lv)).fetchone()
            p=json.loads(data)
            slots=[r for r in p["gear"] if r.get("worn")]
            def bonus(family,key):
                return sum(r.get(family,{}).get(key,0) for r in slots)
            def rank(key):
                t=next((s for s in p["skills"] if s["id"]=="T_"+key),{})
                return t.get("rank",0) if key not in ("TEMPEST","KEEN_SENSES") or t.get("active") else 0
            out.writerow([event,lv,len(slots),bonus("damage","LIGHTNING")+bonus("damage","all"),
                          bonus("damage","ARCANE")+bonus("damage","all"),
                          bonus("bonuses","combat_spellcrit")+bonus("bonuses","combat_generic_crit"),
                          bonus("bonuses","combat_critical_power"),
                          *map(rank,["LIGHTNING","MANATHRUST","CHAIN_LIGHTNING","SHOCK","TEMPEST","KEEN_SENSES"])])


def read_budget():
    with (DEST / "budget.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def mind_budget():
    """Separate opportunity counts for the weapon-level experiment."""
    directory,run=ROUTES["Iris"]
    path=ROOT/".win/ai"/directory/"battle.sqlite3"
    counts=Counter()
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        for lv,raw in db.execute("SELECT level,data FROM events WHERE run=? AND kind='pickup' AND level<=48", (run,)):
            item=json.loads(raw)["item"]
            if item["subtype"]!="mindstar" or item["quality"]=="unique" and not item.get("affixes"):
                continue
            i=next(i+1 for i,v in enumerate(LEVELS) if lv<=v or i==5)
            q=dict(normal="b",ego="e",rare="r",unique="a")[item["quality"]]
            counts[i,item["tier"],q]+=1
    finally:
        db.close()
    with (DEST/"mind-budget.csv").open("w",encoding="utf8",newline="") as f:
        out=csv.writer(f)
        out.writerow(["stage","tier","quality","count"])
        for key,n in sorted(counts.items()):
            out.writerow([*key,n])


def weapon_plan():
    with (DEST/"mind-budget.csv").open(encoding="utf8") as f:
        keys={r["stage"]+"mindstar"+r["tier"]+r["quality"] for r in csv.DictReader(f)}
    keys.update(r["stage"]+"staff"+r["tier"]+r["quality"] for r in read_budget()
                if r["family"]=="staff" and r["route"]=="Iris")
    return ",".join(sorted(keys|{"1staff1b","1mindstar1b"}))


def plan():
    keys = {"1staff1b", "1arrow1b", "1longbow1b"}
    for row in read_budget():
        k = row["stage"] + row["family"] + row["tier"]
        keys.update([k + row["quality"], k + "b"])
    return ",".join(sorted(keys))


if __name__ == "__main__":
    collect()
    print(len(plan().split(",")), len(plan()))
