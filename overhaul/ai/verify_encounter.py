"""Paired real-engine tests from a player save at the first visible threat."""
import argparse
import json
import sqlite3
import time
from collections import Counter
import verify_ai as qa
from paired import extract,trial_path,public_state,fingerprint,digest,summary,down
from checkpoints import locate,atomic,now
from expedition import Expedition,enemies
from battle import PLANS,verify_plans

def sample(folder,spec,idx,enabled):
    tag=f"trial-f{idx:02d}-{qa.STAMP}"
    extract(folder,spec["snapshot"],tag)
    root=trial_path(folder,tag)
    cold=time.perf_counter()
    with qa.engine(tag,spec["name"],True):
        a=Expedition(root,qa.PORT)
        start=public_state(a)
        start["visible"]=sorted((v["x"],v["y"],v["name"],v["hp"],v["hostile"]) for v in a.state["visible"])
        start["shields"]=[v["displacement"] for v in a.state["visible"] if v.get("displacement")]
        assert (enemies(a.state) or spec.get("descend") or spec.get("floor")) and a.state["phase"]=="ready"
        assert fingerprint()==spec["version"],"Source changed during paired encounter"
        if "start" in spec:assert digest(start)==digest(spec["start"]),"Different public state"
        else:spec["start"]=start
        battle=a.policy["battle"]
        plans={k:battle[k] for k in PLANS if k in battle}
        begin=time.perf_counter()
        if spec.get("descend"):
            a.prepare()
            exits=down(a.state)
            assert len(exits)==1 and a.move_on(exits[0])
            assert a.state["phase"]=="ready" and (enemies(a.state) or spec.get("floor"))
        contact=summary(a)
        # Stairs refresh tool rules with the newly equipped item's public
        # name and cooldown. Apply the A/B switch to the final command.
        switched=[r for plan in plans.values() for r in plan["rules"]
                  if r.get("skill") in spec["rules"] and r.get("label","").startswith(spec.get("prefix",""))]
        assert switched
        for r in switched:r["disabled"]=not enabled
        verify_plans(plans,a.hero)
        sent=digest(plans)
        a.run("floor" if spec.get("floor") else "fight",limit=spec["limit"])
        first=summary(a)
        if a.state["reason"]=="withdraw" and not a.withdraw():
            if a.state["reason"] in ("action","arrived-or-interrupted"):a.state["reason"]="withdraw-interrupted"
        ended=time.perf_counter()
        end=summary(a)
        assert not a.book.get("halt")
        assert not a.state.get("fault")
    qa.integrity(tag)
    with sqlite3.connect((qa.WORK/tag/"battle.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        events=[(k,json.loads(d)) for k,d in db.execute("SELECT kind,data FROM events ORDER BY seq")]
    tactics=Counter(o["skill"] for k,o in events if k=="tactic")
    labels={r["label"] for r in switched}
    fired=sum(k=="tactic" and d["label"] in labels for k,d in events)
    assert enabled or fired==0,"A disabled rule was executed"
    hits=[o for k,o in events if k=="damage" and o["unit"]=="player"]
    with sqlite3.connect((qa.WORK/tag/"battle.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        transfers=db.execute("select seq,received_seq,redirected,received_loss,recipient from displacements").fetchall()
    allies={name for _,_,name,_,hostile in start["visible"] if not hostile}
    harm=[o for k,o in events if k=="damage" and o["name"] in allies and o["loss"]>0]
    kills=[o["name"] for k,o in events if k=="death"]
    info=dict(index=idx,profile=tag,start=digest(start),enabled=enabled,cold=round(begin-cold,5),contact=contact,
        seconds=round(ended-begin,5),first=first,end=end,skills=dict(tactics),damage=round(sum(h["loss"] for h in hits),3),
        plan=sent,switched=sorted(labels),fired=fired,
        transfers=transfers,transferLoss=round(sum(h["loss"] for h in hits if h.get("displacedBy")),3),
        low=min((round(o["hp"]/o["maxhp"],4) for k,o in events if k=="action" and o.get("maxhp")),default=None),
        shield=round(sum(h.get("shield",0) for h in hits),3),killed=kills,events=len(events),
        allyLoss=round(sum(h["loss"] for h in harm),3),allyDead=sorted(allies.intersection(kills)),
        friendlyHits=sum(h.get("owner")=="player" for h in harm))
    print(now(),idx,enabled,end["reason"],end["hp"],end["actions"],info["damage"],end["threats"],
          {k:n for k,n in tactics.items() if k in spec["rules"]},kills,flush=True)
    return info

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("snapshot")
    ap.add_argument("name")
    ap.add_argument("--rules",nargs="+",default=["@cover","@sidestep"])
    ap.add_argument("--pairs",type=int,default=3)
    ap.add_argument("--descend",action="store_true")
    ap.add_argument("--floor",action="store_true")
    ap.add_argument("--prefix",default="")
    ap.add_argument("--limit",type=int,default=72)
    ap.add_argument("--port",type=int,default=17647)
    args=ap.parse_args()
    folder,_=locate(args.batch)
    qa.OUT.mkdir(parents=True)
    qa.PORT=args.port
    spec=dict(snapshot=args.snapshot,name=args.name,version=fingerprint(),rules=args.rules,
              when=now().isoformat(),limit=args.limit,descend=args.descend,floor=args.floor,prefix=args.prefix,tests=[])
    out=folder/"encounters"/(qa.STAMP+".json")
    out.parent.mkdir(exist_ok=True)
    print(out,flush=True)
    for j in range(args.pairs):
        for enabled in (bool(j%2),not j%2):
            spec["tests"].append(sample(folder,spec,len(spec["tests"]),enabled))
            atomic(out,spec)
