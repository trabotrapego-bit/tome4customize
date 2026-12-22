"""Check closed paired fixtures without consulting a live game or changing a recorded result."""
import argparse
from collections import Counter
from contextlib import closing
import json
import sqlite3

from ai import WORK
from checkpoints import atomic,locate,read
from paired import safe
from sync_guard import KINDS,normalize,replay_batches


def history(sample,seed,pair):
    profile=safe(sample["profile"])
    root=WORK/profile
    assert profile.startswith("fixture-defense") and (root/".disposable").is_file()
    stream=[]
    with closing(sqlite3.connect((root/"battle.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        assert db.execute("PRAGMA quick_check").fetchone()==("ok",)
        batches=replay_batches(db,seed,pair)
        old=sample["batches"]
        assert [(v["seed"],v["draws"],v["start"],v["end"]) for v in old]==[
            (v["seed"],v["draws"],v["start"],v["end"]) for v in batches]
        for kind,zone,depth,tick,action,data in db.execute(
                "SELECT kind,zone,depth,tick,action,data FROM events ORDER BY seq"):
            if kind not in KINDS and kind not in ("shot","melee","pickup"):continue
            stream.append((kind,zone,depth,tick,action,normalize(json.loads(data))))
    return stream,batches


def first_delta(a,b):
    return next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),
                None if len(a)==len(b) else min(len(a),len(b)))


def audit(folder):
    results=[]
    for path in sorted((folder/"defense").glob("*.json")):
        r=read(path)
        if r.get("seed") is None:continue
        samples=r["samples"]
        for i in range(0,len(samples)-1,2):
            x,y=sorted(samples[i:i+2],key=lambda s:s["arm"])
            assert (x["arm"],y["arm"])==("A","B")
            a,left=history(x,r["seed"],i//2)
            b,right=history(y,r["seed"],i//2)
            delta=first_delta(a,b)
            strict=first_delta(left,right)
            counts=Counter(e[0] for e in a)
            same=r["A"]==r["B"] and not r.get("rescue")
            if r.get("replicas"):assert same
            summaryFields=("result","area","known","load","clear","actions","hp","position","phase","frozen",
                           "threats","quests","deaths","pickups","killed","bosses","finished")
            differences=[k for k in summaryFields if x.get(k)!=y.get(k)]
            record=dict(source=path.name,version=r["version"],pair=i//2+1,seed=left[0]["seed"],
                        samePolicy=same,replicas=bool(r.get("replicas")),summaryDifferences=differences,
                        replicaMatch=not differences and delta is None and strict is None if r.get("replicas") else None,
                        deaths=[x["deaths"],y["deaths"]],pickups=[x["pickups"],y["pickups"]],
                        start=r["signature"],profiles=[x["profile"],y["profile"]],
                        policies=[r["A"],r["B"]],actions=[x["actions"],y["actions"]],
                        result=[x["result"],y["result"]],hp=[x["hp"],y["hp"]],
                        events=[len(a),len(b)],countsA=counts,equalEvents=delta is None,
                        firstDifferentEvent=None if delta is None else dict(index=delta+1,
                            rows=[v[delta][:5] if delta<len(v) else None for v in (a,b)]),
                        strictMatch=strict is None,batches=[len(left),len(right)],
                        differentDraws=[dict(batch=j+1,counts=[m["draws"],n["draws"]])
                            for j,(m,n) in enumerate(zip(left,right)) if m["draws"]!=n["draws"]],
                        firstStrictDifference=None if strict is None else dict(index=strict+1,
                            rows=[v[strict] if strict<len(v) else None for v in (left,right)]))
            results.append(record)
    atomic(folder/"seed-audit.json",results)
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    for s in audit(locate(p.parse_args().batch)[0]):
        print(s["version"][:10],s["seed"],s["actions"],s["events"],s["equalEvents"],s["strictMatch"],
              len(s["differentDraws"]),s["result"],s["summaryDifferences"] if s["replicas"] else "policy comparison")
