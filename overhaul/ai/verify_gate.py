"""Interleave acknowledgement-only and refreshed entrance handling on identical offline copies."""
import argparse
import time
from checkpoints import atomic,locate,now,read
from paired import digest,public_state,extract,trial_path,fingerprint
from voyage import cross,entered,marker,Expedition
import verify_ai as qa


def ack_only(a,before):
    # Baseline uses the first acknowledgement without observing delayed popups.
    for _ in range(6):
        if marker(a.state)!=before:break
        d=a.state.get("dialog") or {}
        if "transmogrification chest" not in d.get("title","").lower():break
        if d["kind"]=="mod.dialogs.ShowEquipInven":
            a.chest()
            a.act("key","transition",key="EXIT")
        else:
            close=next((b for b in d.get("buttons",[]) if b["text"].casefold()=="close"),None)
            if not close:break
            a.act("button","transition",index=close["index"])
    a.m.state=a.m.observe()
    return marker(a.state)!=before


def trial(root,r,fresh):
    profile=f"trial-gate{len(r['samples'])}-{qa.STAMP}"
    extract(root,r["save"],profile)
    with qa.engine(profile,r["name"],True):
        a=Expedition(trial_path(root,profile),qa.PORT)
        start=public_state(a)
        origin=marker(a.state)
        assert r["version"]==fingerprint() and digest(start)==r.setdefault("initial",digest(start))
        gates=[v for v in a.m.points() if r["entrance"].casefold() in v[0].casefold()]
        assert len(gates)==1
        route=dict(remaining=[r["entrance"]],destinations=[])
        stable=a.finish_stairs
        if not fresh:a.finish_stairs=lambda area:ack_only(a,area)
        begin=time.perf_counter()
        fault=None
        try:
            if cross(a,route,gates[0]):entered(a,route)
        except RuntimeError as e:
            fault=str(e)
            if "stale state" not in fault:raise
        elapsed=time.perf_counter()-begin
        events=a.book["history"]
        passed=(len(route["destinations"])==1 and not route["remaining"] and marker(a.state)!=origin)
        result=dict(profile=profile,refresh=fresh,wall=round(elapsed,6),area=marker(a.state),fault=fault,
                    arrival=passed,actions=a.state["actions"],decisions=[h["op"] for h in events],
                    notices=[h["dialog"] for h in events if h.get("dialog")],atFinish=route.copy())
        print(now(),fresh,passed,round(elapsed,4),fault,result["notices"],flush=True)
        # Finish any outstanding popup for cleanup only, never issue stairs a second time.
        a.finish_stairs=stable
        if not passed:assert a.finish_stairs(origin)
        for _ in range(8):
            if a.state["phase"]=="ready":break
            if not a.decide_dialog():raise RuntimeError(a.state.get("dialog"))
        final=public_state(a)
        result.update(kept=[item for h in events for item in h.get("kept",[])],
                      transmuted=[item for h in events for item in h.get("transmute",[])],
                      stairs=sum(h["op"]=="stairs" for h in events),
                      crossings=sum(h["area"]!=h["end"]["area"] for h in events),
                      quests=final["quests"],inventory=digest([final["gear"],final["pack"]]),
                      cleanupSteps=len(events)-len(result["decisions"]))
        assert result["stairs"]==result["crossings"]==1
    qa.integrity(profile)
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name","entrance"):ap.add_argument(key)
    ap.add_argument("--port",type=int,default=17647)
    ap.add_argument("--pairs",type=int,default=2)
    args=ap.parse_args()
    qa.OUT.mkdir(parents=True)
    qa.PORT=args.port
    root,_=locate(args.batch)
    file=root/"gates"/(qa.STAMP+".json")
    file.parent.mkdir(exist_ok=True)
    print(file,flush=True)
    r=dict(version=fingerprint(),save=args.save,name=args.name,entrance=args.entrance,samples=[])
    for i in range(args.pairs):
        for fresh in (bool(i%2),not bool(i%2)):
            sample=trial(root,r,fresh)
            r["samples"].append(sample)
            atomic(file,r)
            if sample["wall"]>=10 or fresh and not sample["arrival"]:raise RuntimeError(sample)
    print("identical", {key:len({digest(v[key]) for v in r["samples"]})==1
          for key in ("inventory","quests","kept","transmuted")})
