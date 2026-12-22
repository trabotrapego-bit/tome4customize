"""Test a visible world-map entrance with and without short-lived patrol memory."""
import argparse
import time
from collections import Counter
from checkpoints import atomic,locate,now
from paired import digest,public_state,extract,trial_path,fingerprint
from voyage import go_world,entered,marker,Expedition,enemies
from sync_guard import batch_seeds
import verify_ai as qa


def trial(root,r,detour):
    profile=f"trial-road{len(r['samples'])}-{qa.STAMP}"
    extract(root,r["save"],profile)
    with qa.engine(profile,r["name"],True):
        a=Expedition(trial_path(root,profile),qa.PORT)
        v=public_state(a)
        assert a.state["zone"]=="wilderness"
        assert digest(v)==r.setdefault("initial",digest(v)) and fingerprint()==r["version"]
        route=dict(remaining=[r["entrance"]],destinations=[],direction=r["scout"] or [0,0])
        if r["scout"]:
            assert not any(r["entrance"].casefold() in name.casefold() for name,*_ in a.m.points())
            assert digest(sorted(a.state["visible"],key=lambda t:(t["x"],t["y"])))==r.setdefault(
                "visible",digest(sorted(a.state["visible"],key=lambda t:(t["x"],t["y"]))))
        if r["seed"] is not None:
            a.m.batch_seed=batch_seeds(r["seed"],len(r["samples"])//2).__next__
        start=time.perf_counter()
        if go_world(a,route,detour=detour or r["staging"] or bool(r["scout"]),stage=detour and r["staging"],
                    scout_detour=None if r.get("memory") else detour if r["scout"] else True,
                    remember_patrol=detour or not r.get("memory")):entered(a,route)
        elapsed=time.perf_counter()-start
        loc=marker(a.state)
        history=a.book["history"]
        trail=[h["end"] for h in history]
        mode=("stage" if detour else "detour") if r["staging"] else ("detour" if detour else "direct")
        if r["scout"]:mode="scout-detour" if detour else "evade"
        if r.get("memory"):mode="remember" if detour else "visible"
        sample=dict(profile=profile,mode=mode,seconds=round(elapsed,5),
                    lostPatrol=route.get("lostPatrol",[]),
                    arrival=not route["remaining"],zone=loc,actions=a.state["actions"],reason=a.state["reason"],
                    known=a.state["map"]["known"],hp=a.state["player"]["hp"],
                    minHp=min([v["health"][0]]+[h["hp"] for h in trail]),calls=dict(Counter(h["op"] for h in history)),
                    threats=[v["name"] for v in enemies(a.state)],trail=[[h["x"],h["y"]] for h in trail])
        print(now(),{k:d for k,d in sample.items() if k!="trail"},flush=True)
        for _ in range(6):
            if a.state["phase"]!="dialog":break
            if not a.decide_dialog():raise RuntimeError(a.state["dialog"])
    qa.integrity(profile)
    return sample


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name","entrance"):ap.add_argument(key)
    ap.add_argument("--port",type=int,default=17649)
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--scout",type=int,nargs=2,help="Compare scouting around enemies before the entrance is known")
    ap.add_argument("--seed",type=int)
    ap.add_argument("--staging",action="store_true",help="Compare approach-and-hold with existing detours")
    ap.add_argument("--memory",action="store_true",help="Compare repeat detection after a patrol disappears")
    args=ap.parse_args()
    if args.memory and not args.scout:ap.error("--memory requires --scout")
    if args.staging and args.scout:ap.error("Choose one comparison")
    if args.seed is not None and not 0<=args.seed<2**31:ap.error("Seed out of range")
    qa.OUT.mkdir(parents=True)
    qa.PORT=args.port
    root,_=locate(args.batch)
    file=root/"patrol"/(qa.STAMP+".json")
    file.parent.mkdir(exist_ok=True)
    print(file,flush=True)
    r=dict(version=fingerprint(),save=args.save,name=args.name,entrance=args.entrance,staging=args.staging,
           scout=args.scout,seed=args.seed,memory=args.memory,samples=[])
    for i in range(args.pairs):
        for detour in (bool(i%2),not bool(i%2)):
            sample=trial(root,r,detour)
            r["samples"].append(sample)
            atomic(file,r)
            if sample["seconds"]>=10:raise RuntimeError(sample)
