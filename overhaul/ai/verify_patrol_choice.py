"""Exercise real patrol contacts, from isolated copies of a world-map save."""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from ai import WORK
import verify_ai as qa
from battle import patrol_policy
from checkpoints import atomic,locate
from paired import Expedition,digest,public_state,fingerprint,safe,marker,enemies
from expedition import known_step
from resume_field import unpack
from save_points import verify
from voyage import go_world


def contact(a,goal,seed):
    # Move towards a visible patrol for this test only. No teleportation,
    # synthetic enemies, or changed detection ranges.
    for i in range(35):
        s=a.state
        if s["phase"]!="ready" or s["zone"]!="wilderness":break
        seen=enemies(s)
        if any(not v.get("patrol") for v in seen):break
        p=s["player"]
        if seen:
            foe=min(seen,key=lambda v:max(abs(v["x"]-p["x"]),abs(v["y"]-p["y"])))
            point=foe["x"],foe["y"]
        else:
            point=next((t[1:] for t in a.m.points() if goal.lower() in t[0].lower()),None)
        if not point or tuple(point)==(p["x"],p["y"]):break
        step=known_step(dict(s,visible=[v for v in s["visible"] if not v.get("patrol")]),point)
        if not step:break
        a.act("move","travel",dir=step,syncSeed=seed+i)
        if any("Skipped patrol:" in line for line in a.state["lines"]):break
    return False


def trial(root,src,meta,goal,policy,index,seed):
    profile=safe(f"fixture-contact{index}-{qa.STAMP}")
    dest=WORK/profile
    dest.mkdir()
    unpack(src,meta,dest/"home")
    (dest/".disposable").touch()
    trial=root/"paired"/profile
    trial.mkdir(parents=True)
    with qa.engine(profile,meta["character"],True):
        a=Expedition(trial,qa.PORT)
        assert a.state["zone"]=="wilderness"
        initial=public_state(a)
        start_gold=a.state["player"]["gold"]
        a.policy.setdefault("travel",{})["patrol"]=patrol_policy(policy)
        t=time.perf_counter()
        r=dict(remaining=[goal],destinations=[],direction=[0,0])
        reached=go_world(a,r) if seed is None else contact(a,goal,seed)
        if a.state.get("patrolBattle") and (a.state.get("dialog") or {}).get("title")=="Ambush!":
            assert a.decide_dialog()
        elapsed=time.perf_counter()-t
        s=a.state
        result=dict(profile=profile,initial=digest(initial),policy=policy,seconds=elapsed,area=marker(s),
                    arrival=reached,actions=s["actions"],phase=s["phase"],dialog=s.get("dialog"),
                    health=s["player"]["hp"],xp=s["player"]["xp"],battle=s.get("patrolBattle",False),
                    startGold=start_gold,gold=s["player"].get("gold"))
    qa.integrity(profile)
    with closing(sqlite3.connect((dest/"battle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        result["contacts"]=[json.loads(d) for d, in db.execute("SELECT data FROM events WHERE kind='patrol' ORDER BY seq")]
        result["deaths"]=db.execute("SELECT count(*) FROM events WHERE kind='death' AND zone='wilderness'").fetchone()[0]
    for item in result["contacts"]:
        p=patrol_policy(policy)
        choice=p if isinstance(p,str) else p["names"].get(item["name"].lower(),p["default"])
        assert item["choice"]==choice and item["automatic"]
        if choice=="fight":assert result["battle"] and not reached and result["phase"]=="ready"
        if choice=="skip":assert result["xp"]==initial["xp"] and result["gold"]==start_gold and not result["deaths"]
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("save")
    ap.add_argument("goal")
    ap.add_argument("policies",nargs="+",help="skip, fight, ask, or a JSON policy")
    ap.add_argument("--port",type=int,default=17649)
    ap.add_argument("--contact-seed",type=int,help="Probe a visible patrol on this route, one step per order")
    args=ap.parse_args()
    qa.OUT.mkdir(parents=True)
    qa.PORT=args.port
    if (WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    root,_=locate(args.batch)
    src=root/"saves"/(safe(args.save)+".zip")
    meta=verify(src)
    out=root/"patrol"/(qa.STAMP+".json")
    out.parent.mkdir(exist_ok=True)
    report=dict(version=fingerprint(),signature=meta["signature"],goal=args.goal,seed=args.contact_seed,samples=[])
    print(out,flush=True)
    for i,mode in enumerate(args.policies):
        sample=trial(root,src,meta,args.goal,json.loads(mode) if mode.startswith("{") else mode,i,args.contact_seed)
        report["samples"].append(sample)
        atomic(out,report)
        print(mode,sample["area"],sample["arrival"],sample["actions"],round(sample["seconds"],3),sample["contacts"],flush=True)
        if sample["seconds"]>=10:raise RuntimeError("Time limit")
        if args.contact_seed is not None and not sample["contacts"]:raise RuntimeError("No patrol encountered")
