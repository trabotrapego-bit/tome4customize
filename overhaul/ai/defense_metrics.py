"""Pool complete fight comparisons only when build, public state and policy match."""
import argparse
import json
from collections import Counter
from contextlib import closing
import sqlite3
from checkpoints import atomic,locate,read
from paired import digest,safe
from ai import WORK
from field_report import SHOT_SELECT


def summarize_sample(row,area):
    profile=safe(row["profile"])
    assert profile.startswith(("fixture-defense","trial-defense"))
    path=WORK/profile/"battle.sqlite3"
    zone,depth=area.rsplit(":",1) if area else (None,0)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        assert db.execute("PRAGMA quick_check").fetchone()==("ok",)
        assert not db.execute("SELECT 1 FROM sessions WHERE closed IS NULL OR fault IS NOT NULL").fetchone()
        hits,damage,taken,actions,pickups=db.execute("""
            SELECT sum(CASE WHEN kind='damage' AND data->>'$.src'='player' AND data->>'$.loss'>0 THEN 1 ELSE 0 END),
                   sum(CASE WHEN kind='damage' AND data->>'$.src'='player' THEN data->>'$.loss' ELSE 0 END),
                   sum(CASE WHEN kind='damage' AND data->>'$.unit'='player' THEN data->>'$.loss' ELSE 0 END),
                   sum(kind='action'),sum(kind='pickup')
            FROM events WHERE (? IS NULL OR (zone=? AND depth=?))""",(zone,zone,int(depth))).fetchone()
        assert (actions,pickups)==(row["actions"],row["pickups"]),profile
        shots=Counter(dict(db.execute("""
            SELECT outcome,count(*) FROM ("""+SHOT_SELECT+""")
            WHERE (? IS NULL OR (zone=? AND depth=?)) GROUP BY outcome""",(zone,zone,int(depth)))))
        low=db.execute("""SELECT min(data->>'after') FROM events WHERE kind='damage'
            AND data->>'unit'='player' AND (? IS NULL OR (zone=? AND depth=?))""",(zone,zone,int(depth))).fetchone()[0]
        args=zone,zone,int(depth)
        stamina,spent=db.execute("""SELECT min(data->>'stamina'),sum((data->>'stamina')<12)
            FROM events WHERE kind='action' AND (? IS NULL OR (zone=? AND depth=?))""",args).fetchone()
        abilities=Counter(dict(db.execute("""SELECT data->>'skill',count(*) FROM events
            WHERE kind='tactic' AND (? IS NULL OR (zone=? AND depth=?)) GROUP BY 1""",args)))
        transfers=[]
        for raw, in db.execute("""SELECT data FROM events WHERE kind='transfer'
            AND (? IS NULL OR (zone=? AND depth=?)) ORDER BY seq""",args):
            d=json.loads(raw)
            w=d.get("loads",{})
            if "actions" in w:assert all(w[k]==0 for k in ("actions","ticks","energy","otherEnergy")),profile
            transfers.append(dict(name=d.get("item",{}).get("name"),loads=w))
    moves=Counter()
    for v in row["landings"]:
        loc=v["landing"]
        if "fromX" not in loc or "requestedX" not in loc or v.get("accepted") is False:continue
        pos=loc["x"],loc["y"]
        moves["blocked" if pos==(loc["fromX"],loc["fromY"]) else
              "arrived" if pos==(loc["requestedX"],loc["requestedY"]) else "deviated"]+=1
    return dict(profile=profile,arm=row["arm"],clear=row["clear"],result=row["result"],
                known=row["known"],actions=actions,pickups=pickups,seconds=row["wall"],
                deaths=row["deaths"],hp=row["hp"],margin=row.get("margin"),playerLoss=round(taken,2),damageEvents=hits,
                directLossCaused=round(damage or 0,2),movement=moves,shots=shots,
                lowestAfterDamage=round(low,2) if low is not None else None,abilities=abilities,
                minStamina=round(stamina,2) if stamina is not None else None,actionsBelow12=spent,
                transfers=transfers,load=row.get("load"))


def report(folder):
    seen=set()
    groups={}
    skipped=[]
    for file in sorted((folder/"defense").glob("*.json")):
        run=read(file)
        rows=run["samples"]
        if not rows or len(rows)%2 or any({pair["arm"] for pair in rows[i:i+2]}!={"A","B"} for i in range(0,len(rows),2)):
            skipped.append(dict(file=file.name,samples=len(rows),reason="incomplete pairing"))
            continue
        spec={k:run.get(k) for k in ("version","initial","signature","area","A","B","danger","orders","skills","rescue","openSelf","route","seed")}
        assert all(spec[k] for k in ("version","initial","signature","area","A","B"))
        group=groups.setdefault(digest(spec),dict(**spec,files=[],samples=[]))
        group["files"].append(file.name)
        for row in rows:
            assert row["profile"] not in seen
            seen.add(row["profile"])
            group["samples"].append(summarize_sample(row,None if run.get("route") else run["area"]))
    for group in groups.values():
        group["totals"]={}
        for arm in "AB":
            rows=[r for r in group["samples"] if r["arm"]==arm]
            if group["rescue"]:
                group["totals"][arm]=dict(n=len(rows),deaths=sum(r["deaths"] for r in rows),
                    hp=[r["hp"] for r in rows],margin=[r["margin"] for r in rows])
                continue
            group["totals"][arm]=dict(n=len(rows),cleared=sum(r["clear"] for r in rows),
               failures=Counter(r["result"] for r in rows if not r["clear"]),
               deaths=sum(r["deaths"] for r in rows),damaging=sum(r["damageEvents"]>0 for r in rows),
               completedSeconds=[r["seconds"] for r in rows if r["clear"]],
               known=[r["known"] for r in rows],loss=[r["playerLoss"] for r in rows])
    result=dict(groups=list(groups.values()),incomplete=skipped)
    atomic(folder/"defense-results.json",result)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    data=report(locate(parser.parse_args().batch)[0])
    for g in data["groups"]:
        print(g["area"],g["version"][:10],g["totals"] if g["rescue"] else
              [(k,v["n"],v["cleared"],v["damaging"],v["loss"]) for k,v in g["totals"].items()])
    print("Unpaired",data["incomplete"])
