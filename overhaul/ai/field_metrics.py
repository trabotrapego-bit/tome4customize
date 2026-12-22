"""Derive wall-clock acceptance counts only from closed expedition archives."""
import argparse
from collections import Counter
import hashlib
import json
from statistics import median
import sqlite3
from checkpoints import read,atomic,locate


def rate(rows,key,gap,calls):
    valid=[v for v in rows if v.get("clearAt") and v.get(key) is not None and v.get(gap)==0
           and v.get(calls) is not None]
    quick=[v for v in valid if v[key]<10]
    return dict(n=len(valid),median=round(median(v[key] for v in valid),4) if valid else None,
                under10=len(quick),under10NoCall=sum(v[calls]==0 for v in quick),
                incompleteOrNotTimed=len(rows)-len(valid))


def metrics(folder):
    manifest=read(folder/"Expedition.json")
    file=folder/"Expedition.sqlite3"
    with file.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==manifest["sha256"]
    db=sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchone()
        assert not db.execute("""SELECT session FROM sessions WHERE fault IS NOT NULL OR closed IS NULL""").fetchall()
        special=set(db.execute("""SELECT DISTINCT run,zone||':'||depth FROM events
            WHERE kind='tactic' AND data->>'$.phase'='boss'
            OR kind='death' AND data->>'$.rank'>=4 AND data->>'$.unit'<>'player'"""))
        groups={"all":[],"ordinary":[],"boss":[],"revisits":[]}
        for run,area,record in db.execute("SELECT run,area,record FROM field_visits ORDER BY run,ordinal"):
            v=json.loads(record)
            if area.startswith(("wilderness:","town-","eidolon-plane:")):continue
            if v["revisit"]:
                groups["revisits"].append(v)
                continue
            groups["all"].append(v)
            groups["boss" if (run,area) in special else "ordinary"].append(v)
        results={}
        for name,rows in groups.items():
            results[name]=dict(n=len(rows),cleared=sum(bool(v.get("clearAt")) for v in rows),
                first=rate(rows,"first","gapToClear","beforeClear"),
                exit=rate(rows,"through","gap","interventions"))
        profiles=read(folder/"field-check.json")["profiles"]
        def total(k):return sum((Counter(p["totals"][k]) for p in profiles),Counter())
        times=total("times")
        stats=sum((Counter(p["stats"]) for p in profiles),Counter())
        assert len(groups["all"])==sum(len(groups[k]) for k in ("ordinary","boss"))
        assert sum(total("counts").values())==manifest["counts"]["field_interventions"]
        assert round(sum(times[k] for k in ("gameBatch","tool","estimatedCodex","human","localOther","unassigned")),3)==round(times["wall"],3)
        assert stats["events"]==manifest["counts"]["events"]
        assert db.execute("SELECT count(*) FROM events WHERE kind='action'").fetchone()[0]==stats["actions"]
        # Span is per character. Two characters can be resident concurrently.
        # The gaps contain development and analysis, with no reliable timer
        # separating operator, Codex and tool time. Never credit them as play.
        spans=sum(p["totals"]["span"] for p in profiles)
        gaps=sum(p["totals"]["between"] for p in profiles)
        routes=[r for p in profiles for r in p["routes"]]
        assert abs(spans-gaps-times["wall"])<=.002*max(len(routes),1)
        coverage=dict(sumPlayerSpans=round(spans,4),betweenRoutes=round(gaps,4),
                      measured=round(times["wall"],4),routes=len(routes),
                      missingReturns=sum(not r["finalReceipt"] for r in routes),
                      faults=sum(r["faults"] for r in routes))
        data=dict(hash=manifest["sha256"],counts=manifest["counts"],floors=results,
            timingCoverage=coverage,
            seconds={k:round(times[k],4) for k in ("wall","gameBatch","tool","estimatedCodex","human","localOther","unassigned")},
            fraction=times["estimatedCodex"]/times["wall"] if times["wall"] else None,calls=total("counts"),
            waiting={k:round(v,3) for k,v in total("estimated").items()},
            outcomes=Counter(r["status"] for p in profiles for r in p["routes"]),
            players=[dict(name=p["name"],hero=p["hero"],seconds=p["totals"]["times"]["wall"],
                span=p["totals"]["span"],between=p["totals"]["between"],
                waits=p["totals"]["waits"],fraction=p["totals"]["fraction"],deaths=p["stats"].get("deaths",0),
                bosses=p["stats"].get("bosses",0),actions=p["stats"]["actions"]) for p in profiles],
            stats={k:stats[k] for k in ("actions","bosses","directBosses","summonBosses","deaths","wear","pickup","recycle","store","levelups")})
        atomic(folder/"metrics.json",data)
        return data
    finally:db.close()


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    r=metrics(locate(ap.parse_args().batch)[0])
    for key in ("floors","seconds","timingCoverage","fraction","stats"):print(key,r[key])
