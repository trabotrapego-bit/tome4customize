"""Compare two local growth policies from the same pre-descent save."""
import argparse
from collections import Counter
import json
import sqlite3
import time
from checkpoints import atomic,locate
from paired import Expedition,digest,extract,trial_path,public_state,fingerprint,marker,enemies
import verify_ai as qa


def audit(profile,area):
    qa.integrity(profile)
    zone,depth=area.rsplit(":",1) if area else (None,0)
    with sqlite3.connect((qa.WORK/profile/"battle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        events=list(db.execute("SELECT kind,data FROM events WHERE (? IS NULL OR (zone=? AND depth=?)) ORDER BY seq",
                               (zone,zone,int(depth))))
    groups={}
    for k,d in events:
        if k in ("death","tactic","action","pickup","effect+","danger-settled"):
            groups.setdefault(k,[]).append(json.loads(d))
    acts=groups.get("action",[])
    dead=groups.get("death",[])
    return dict(actions=len(acts),minHp=min((v["hp"]/v["maxhp"] for v in acts),default=None),
                kills=len(dead),bosses=[v["name"] for v in dead if v.get("rank",0)>=4 and v["unit"]!="player"],
                deaths=sum(v["unit"]=="player" for v in dead),
                freezes=sum(v["unit"]=="player" and v["effect"]=="EFF_FROZEN" for v in groups.get("effect+",[])),
                pickups=len(groups.get("pickup",[])),alarms=len(groups.get("danger-settled",[])),
                tactics=Counter(v["skill"] for v in groups.get("tactic",[])))


def trial(folder,r,arm):
    profile=f"trial-growth{len(r['samples'])}-{qa.STAMP}"
    extract(folder,r["save"],profile)
    with qa.engine(profile,r["name"],True):
        a=Expedition(trial_path(folder,profile),qa.PORT)
        before=public_state(a)
        assert digest(before)==r.setdefault("initial",digest(before)) and fingerprint()==r["version"]
        assert not enemies(a.state) and a.state["phase"]=="ready"
        assert any([pt["x"],pt["y"]]==before["position"] for pt in a.exits())
        a.m.policy_name=r["baseline"] if arm=="A" else None
        start=time.perf_counter()
        assert a.m.develop(start+10),a.state["reason"]
        changes={k:a.m.growth[-1].get(k) for k in ("worn","allocated","points","spentActions")}
        elapsed=time.perf_counter()-start
        assert elapsed<10 and not enemies(a.state)
        assert a.take_stairs(),a.state.get("dialog")
        entry=marker(a.state)
        assert entry==r.setdefault("floor",entry)
        arrived=time.perf_counter()
        a.follow(limit=32,checkpoint=False)
        end=time.perf_counter()
        s=a.state
        sample=dict(profile=profile,arm=arm,growth=changes,loadoutSeconds=round(elapsed,5),
                    total=round(end-start,5),afterEntry=round(end-arrived,5),at=marker(s),
                    reason=s["reason"],phase=s["phase"],visible=[o["name"] for o in enemies(s)],
                    hp=s["player"]["hp"],known=s["map"]["known"],halt=a.book.get("halt"),
                    cleared=any(h.get("cleared") and h["area"]==entry for h in a.book["history"]),
                    ops=[(h["op"],h["end"]["reason"]) for h in a.book["history"]])
        while a.state["phase"]=="dialog":
            if not a.decide_dialog():raise RuntimeError(a.state["dialog"])
    sample.update(audit(profile,entry))
    print({k:v for k,v in sample.items() if k not in ("ops","visible","tactics")},flush=True)
    return sample


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ("batch","save","name","baseline"):ap.add_argument(k)
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port busy")
    qa.OUT.mkdir(parents=True)
    folder,_=locate(args.batch)
    file=folder/"loadout"/(qa.STAMP+".json")
    file.parent.mkdir(exist_ok=True)
    print(file,flush=True)
    r=dict(save=args.save,name=args.name,version=fingerprint(),baseline=args.baseline,samples=[])
    for i in range(args.pairs):
        for arm in ("AB" if i%2==0 else "BA"):
            row=trial(folder,r,arm)
            r["samples"].append(row)
            atomic(file,r)
            if row["halt"] or row["afterEntry"]>=10:raise RuntimeError("Floor time limit")
    print("DONE",len(r["samples"]),flush=True)
