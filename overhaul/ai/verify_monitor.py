"""Pair full monitoring with disabled collection on an identical real floor save."""
import argparse
import json
import sqlite3
from statistics import median
import threading
import time
from datetime import datetime
import verify_ai as qa
from checkpoints import locate,atomic,now
from paired import Expedition,extract,trial_path,marker,digest,public_state,safe,fingerprint
from save_points import verify


def sample(folder,report,record):
    profile=f"trial-watch{len(report['samples'])}-{qa.STAMP}"
    extract(folder,report["save"],profile)
    with qa.engine(profile,report["character"],True):
        qa.do("record",value=record)
        assert qa.read("state")["recording"]==record
        a=Expedition(trial_path(folder,profile),qa.PORT)
        before=public_state(a)
        assert fingerprint()==report["version"] and digest(before)==report.setdefault("start",digest(before))
        assert a.policy["battle"]["pickup"] and digest(a.policy)==report.setdefault("policy",digest(a.policy))
        area=marker(a.state)
        assert area==report.setdefault("area",area)
        reads=[]
        errors=[]
        done=threading.Event()
        expired=threading.Event()
        def panel():
            while not done.wait(.25):
                try:
                    start=time.perf_counter()
                    state=qa.read("state")
                    assert state["recording"]
                    reads.append(round(1000*(time.perf_counter()-start),3))
                except Exception as exc:
                    errors.append(str(exc))
                    return
        def interrupt():
            expired.set()
            qa.ask("pause",timeout=3)
        watcher=threading.Thread(target=panel,daemon=True)
        alarm=threading.Timer(10,interrupt)
        base=a.state["activeMs"]
        if record:watcher.start()
        alarm.start()
        try:
            t=now()
            start=time.perf_counter()
            a.follow(96,loot=True,checkpoint=True,until_exit=True)
            wall=time.perf_counter()-start
        finally:
            done.set()
            alarm.cancel()
            if record:watcher.join(4)
        f=a.book["floors"].get(area,{})
        first=next((h for h in a.book["history"] if h.get("cleared") and not h.get("invalidated")),None)
        state=a.state
        finish=public_state(a)
        out=dict(profile=profile,mode="full" if record else "bare",area=area,finish=marker(state),
                 actions=state["actions"],through=round(wall,6),reason=state["reason"],
                 activeMs=state["activeMs"]-base,known=f.get("known"),clear=bool(f.get("done")),
                 first=round((datetime.fromisoformat(first["at"])-t).total_seconds(),6) if first else None,
                 firstActions=first["end"]["actions"] if first else 0,health=finish["health"],
                 pack=finish["pack"],gear=finish["gear"],load=finish["load"],lootDigest=digest([finish["pack"],finish["gear"]]),
                 deferred=a.book["deferred"],errors=errors,panelMs=reads,
                 timeout=bool(expired.is_set() or a.book.get("halt") or wall>=10))
    qa.integrity(profile)
    with sqlite3.connect((qa.WORK/profile/"battle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        out["events"],out["pickups"]=db.execute("select count(*),sum(kind='pickup') from events").fetchone()
    return out


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("save")
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--resume",help="Resume the saved ABBA schedule without erasing any result")
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    folder,_=locate(args.batch)
    meta=verify(folder/"saves"/(safe(args.save)+".zip"))
    path=folder/"performance"/(safe(args.resume or qa.STAMP)+".json")
    path.parent.mkdir(exist_ok=True)
    r=dict(save=args.save,signature=meta["signature"],character=meta["character"],version=fingerprint(),samples=[])
    if args.resume:
        old=json.loads(path.read_text("utf8"))
        assert all(old[k]==v for k,v in r.items() if k!="samples")
        assert not any(v["timeout"] or v["errors"] for v in old["samples"])
        r=old
    print(path,flush=True)
    for pair in range(args.pairs):
        for offset,mode in enumerate([bool(pair%2),not pair%2]):
            index=pair*2+offset
            if index<len(r["samples"]):
                assert r["samples"][index]["mode"]==("full" if mode else "bare")
                continue
            s=sample(folder,r,mode)
            r["samples"].append(s)
            atomic(path,r)
            print(s["mode"],s["first"],s["through"],s["actions"],s["finish"],s["known"],s["clear"],s["events"],
                  s["pickups"],len(s["panelMs"]),s["lootDigest"][:8],s["errors"],flush=True)
            if s["timeout"]:raise RuntimeError("Floor time limit")
            if s["errors"]:raise RuntimeError("Panel error")
    def finished(v):
        return v["clear"] and v["first"] is not None and v["finish"]!=v["area"] and not v["timeout"]
    paired=[]
    for i in range(0,len(r["samples"]),2):
        two=r["samples"][i:i+2]
        if len(two)==2 and all(map(finished,two)) and len({(v["finish"],v["known"],v["lootDigest"]) for v in two})==1:
            paired.extend(two)
    r["completed"]={mode:sum(finished(v) for v in r["samples"] if v["mode"]==mode) for mode in ("bare","full")}
    r["matched"]=[v["profile"] for v in paired]
    if not paired:
        atomic(path,r)
        raise RuntimeError("No pair with the same finish, exploration and inventory")
    r["medians"]={mode:{k:median(v[k] if k!="aps" else v["actions"]/v["through"]
                        for v in paired if v["mode"]==mode) for k in ("first","through","aps")} for mode in ("bare","full")}
    r["sameCoverage"]=len({(v["finish"],v["known"]) for v in paired})==1
    r["sameLoadout"]=len({v["lootDigest"] for v in paired})==1
    r["retained"]=r["medians"]["full"]["aps"]/r["medians"]["bare"]["aps"]
    atomic(path,r)
    print("RESULT",r["medians"],r["sameCoverage"],r["sameLoadout"],r["retained"])
