"""Compare same-save equipment replacement with recycling off and on."""
import argparse
import json
import sqlite3
import time
import verify_ai as qa
from checkpoints import atomic,locate
from paired import Expedition,digest,extract,fingerprint,public_state,trial_path


def trial(root,r,mode):
    profile=f"trial-gear{len(r['samples'])}-{qa.STAMP}"
    extract(root,r["save"],profile)
    with qa.engine(profile,r["name"],True):
        a=Expedition(trial_path(root,profile),qa.PORT)
        if r["prepareOld"]:
            # A saved post-swap incident has both quivers. Refit the old one
            # in the disposable profile, retaining every item before timing.
            source=qa.ask("growth-state")
            assert not source["unsafe"] and source["phase"]=="ready"
            old,=[x for x in source["player"]["gear"] if x.get("wearable") and x["name"]==r["prepareOld"]
                  and x["slot"]==r["slot"] and x.get("location")=="INVEN"]
            a.act("wear",index=old["index"],expect=old["name"])
        v=public_state(a)
        assert digest(v)==r.setdefault("initial",digest(v)) and fingerprint()==r["version"]
        start=qa.ask("growth-state")
        before=start["player"]
        preview=qa.ask("growth",full=True,rev=start["rev"])
        opts=[x for x in preview["candidates"] if x["slot"]==r["slot"] and x["replace"]
              and x["wearable"] and (x.get("gain") or 0)>0]
        assert opts,preview["equipment"]
        pick=sorted(opts,key=lambda x:(-x["gain"],x["name"]))[0]
        assert pick["name"]==r.setdefault("replacement",pick["name"])
        predicted=qa.ask("simulate",rev=start["rev"],ref=pick["ref"],recycleReplaced=mode)
        plan,=predicted["items"]
        assert not plan.get("partial") and plan["changes"] and digest(public_state(a))==digest(v)
        if not mode and plan["forecast"]["overBy"]:
            # A risky option must now stop in advance. The explicitly ordered
            # manual comparison in this disposable copy checks the counterfactual.
            stop=qa.ask("growth",op="apply",wear=[pick["ref"]],ticket=preview["ticket"],rev=start["rev"],
                        recycleReplaced=False)
            assert stop["stop"]=="predicted-overload" and stop["overload"]==plan and not stop["spentActions"]
            assert digest(qa.ask("growth-state"))==digest(start)
            new=next(x for x in before["gear"] if x.get("ref")==pick["ref"])
            t=time.perf_counter()
            a.act("wear",index=new["index"],expect=new["name"])
            receipt=dict(worn=[dict(slot=pick["slot"],name=new["name"],replaced=pick["replaces"])],
                         spentActions=a.state["actions"]-start["actions"])
            manual=True
        else:
            t=time.perf_counter()
            receipt=qa.ask("growth",op="apply",wear=[pick["ref"]],ticket=preview["ticket"],rev=start["rev"],
                           **({} if mode else {"recycleReplaced":False}))
            manual=False
        ms=round((time.perf_counter()-t)*1000,3)
        end=qa.ask("growth-state")
        p=end["player"]
        assert not receipt.get("stop") and receipt.get("worn"),receipt
        record=receipt["worn"][0]
        assert p["load"]==plan["forecast"]["load"] and p["maxLoad"]==plan["forecast"]["maxLoad"]
        assert not record.get("deviations"),record
        assert any(o["worn"] and o["ref"]==pick["ref"] and o["location"]==pick["slot"] for o in p["gear"])
        assert any(o["ref"]==pick["replace"] for o in p["gear"])!=mode
        assert bool(record.get("recycled"))==mode,record
        delta=round(p["gold"]-before["gold"],2)
        assert delta==record.get("gold",0) and (delta>0)==mode
        try:qa.ask("growth",op="apply",wear=[pick["ref"]],ticket=preview["ticket"])
        except RuntimeError as e:assert "stale" in str(e)
        else:raise AssertionError("accepted stale ticket")
        assert qa.ask("growth-state")["rev"]==end["rev"]
        after=public_state(a)
        if not mode:after["pack"].remove(record["replaced"])
        after.pop("load")
        assert digest(after)==r.setdefault("sameExceptOldAndLoad",digest(after))
        sample=dict(profile=profile,enabled=mode,load=[before["load"],p["load"]],gold=delta,
                    actions=receipt["spentActions"],ms=ms,receipt=record,staleRejected=True,simulation=plan,
                    predictedStopThenManual=manual)
        print(sample,flush=True)
    qa.integrity(profile)
    with sqlite3.connect(qa.WORK/profile/"battle.sqlite3") as db:
        changes=[json.loads(x[0]) for x in db.execute("SELECT data FROM events WHERE kind='recycle'")]
        assert len(changes)==int(mode),changes
        if mode:
            e=changes[0]
            assert e["replacedBy"]==record["name"] and e["item"]["name"]==record["replaced"]
            assert e["loadBefore"]-e["loadAfter"]==record["loadFreed"] and round(e["gold"],2)==delta
    return sample


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name","slot"):ap.add_argument(key)
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--prepare-old",help="Refit this exact item in each isolated copy before comparing")
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    root,_=locate(args.batch)
    target=root/"equipment"/(qa.STAMP+".json")
    target.parent.mkdir(exist_ok=True)
    print(target,flush=True)
    r=dict(save=args.save,name=args.name,slot=args.slot,prepareOld=args.prepare_old,version=fingerprint(),samples=[])
    for i in range(args.pairs):
        for flag in (not bool(i%2),bool(i%2)):
            r["samples"].append(trial(root,r,flag))
            atomic(target,r)
        on,off=sorted(r["samples"][-2:],key=lambda v:not v["enabled"])
        assert on["actions"]==off["actions"] and off["load"][1]-on["load"][1]==on["receipt"]["loadFreed"]>0
    print("PASS",len(r["samples"]),flush=True)
