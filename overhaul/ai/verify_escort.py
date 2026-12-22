"""Paired, fresh copies of a save with a visible companion. Compare projectile safety only."""
import argparse
import sqlite3
import json
import time
from collections import Counter
import verify_ai as qa
from paired import digest, extract, trial_path, public_state, fingerprint, summary, marker
from checkpoints import now, locate, atomic
from expedition import Expedition
from battle import verify_plans, PLANS


def trial(folder,spec,enabled):
    idx=len(spec["results"])
    tag=f"trial-guard{idx:02d}-{qa.STAMP}"
    extract(folder,spec["save"],tag)
    with qa.engine(tag,spec["name"],True):
        a=Expedition(trial_path(folder,tag),qa.PORT)
        assert fingerprint()==spec["version"],"Code or policy changed during paired trials"
        start=public_state(a)
        start["party"]=sorted((v["name"],v["x"],v["y"],v["hp"]) for v in a.state["visible"] if not v["hostile"])
        assert any(e[0]==spec["ally"] for e in start["party"])
        assert digest(spec.setdefault("start",start))==digest(start)
        battle=a.policy["battle"]
        plans={k:battle[k] for k in PLANS if k in battle}
        changed=0
        for plan in plans.values():
            for r in plan["rules"]:
                if "friendBuffer" in r:
                    changed+=1
                    if not enabled:
                        del r["friendBuffer"]
                        if r.get("avoidFriends"):r.pop("avoidLine",None)
        assert changed
        verify_plans(plans,a.hero)
        t=time.perf_counter()
        a.follow(96,checkpoint=True)
        elapsed=round(time.perf_counter()-t,4)
        state=summary(a)
        floors=[k for k,v in a.book["floors"].items() if v.get("done")]
        success=marker(a.state) in floors and state["reason"]=="saved"
        assert not a.state.get("fault") and not a.book.get("halt"),a.status()
    qa.integrity(tag)
    with sqlite3.connect((qa.WORK/tag/"battle.sqlite3").as_uri()+"?mode=ro",uri=True) as con:
        events=[(k,json.loads(v)) for k,v in con.execute("SELECT kind,data FROM events ORDER BY id")]
    ally=spec["ally"]
    hits=[v for k,v in events if k=="damage" and v["name"]==ally and v.get("owner")=="player" and v["loss"]>0]
    kills=[v for k,v in events if k=="death"]
    tactics=Counter(v["skill"] for k,v in events if k=="tactic")
    result=dict(profile=tag,start=digest(start),enabled=enabled,completed=success,floors=floors,seconds=elapsed,end=state,
                explored={k:f.get("known") for k,f in a.book["floors"].items()},
                pickups=sum(k=="pickup" for k,v in events),allyHits=len(hits),allyLoss=round(sum(h["loss"] for h in hits),2),
                allyDamage=dict(Counter(h.get("skill","ongoing") for h in hits)),
                allyDead=any(v["name"]==ally for v in kills),death=any(v["unit"]=="player" for v in kills),
                bosses=[v["name"] for v in kills if v.get("rank",1)>=4],skills=dict(tactics),
                playerLoss=round(sum(v["loss"] for k,v in events if k=="damage" and v["unit"]=="player"),1),
                avoided=sum(k=="tactic" and bool(v.get("avoidedLine")) for k,v in events))
    print(now(),idx,enabled,state["reason"],floors,elapsed,result["pickups"],result["allyHits"],result["allyLoss"],
          result["allyDead"],result["playerLoss"],result["bosses"],flush=True)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name","ally"):ap.add_argument(key)
    ap.add_argument("--pairs",type=int,default=3)
    ap.add_argument("--port",type=int,default=17647)
    args=ap.parse_args()
    folder,_=locate(args.batch)
    qa.PORT=args.port
    qa.OUT.mkdir(parents=True)
    spec=dict(when=now().isoformat(),version=fingerprint(),save=args.save,name=args.name,ally=args.ally,results=[])
    out=folder/"escorts"/(qa.STAMP+".json")
    out.parent.mkdir(exist_ok=True)
    print(out,flush=True)
    for i in range(args.pairs):
        for enabled in (bool(i%2),not i%2):
            spec["results"].append(trial(folder,spec,enabled))
            atomic(out,spec)

if __name__=="__main__":main()
