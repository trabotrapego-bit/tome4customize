"""Real-game regression and benchmark runner. Never opens an existing profile for play."""
from datetime import datetime
from pathlib import Path
from statistics import median
import argparse
import contextlib
import json
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import zipfile
from urllib.request import urlopen
from ai import ARCHER, HERE, WORK, call, valid_name

PORT=17649
STAMP=datetime.now().strftime("%Y%m%d-%H%M%S-%f")
OUT=WORK/"tests"/STAMP
REPORT={}


def ask(cmd,**k): return call(cmd,PORT,**k)


def do(cmd,**params):
    r=ask(cmd,**params)
    state=ask("wait",rev=r["rev"],timeout=40)
    assert state["done"] and not state["fault"],state
    return state


def read(route="status"):
    with urlopen(f"http://127.0.0.1:{PORT}/api/{route}",timeout=4) as r: return json.load(r)


def save_report(label,data):
    REPORT[label]=data
    (OUT/"result.json").write_text(json.dumps(REPORT,indent=2,ensure_ascii=False),encoding="utf-8")
    print(label,json.dumps(data,ensure_ascii=False)[:900],flush=True)


@contextlib.contextmanager
def engine(profile,name,load=False):
    command=[sys.executable,"-B",str(HERE/"ai.py"),"load" if load else "start",
             "--name",name,"--profile",profile,"--port",str(PORT)]
    with (OUT/(profile+".log")).open("ab") as log:
        p=subprocess.Popen(command,stdout=log,stderr=log)
        try:
            end=time.monotonic()+100
            while time.monotonic()<end:
                assert p.poll() is None,"Host exited, see "+str(log.name)
                try: state=read()
                except OSError: time.sleep(.2); continue
                assert not state["fault"],state
                if state["phase"] in ("ready","birth","dialog"):break
                time.sleep(.1)
            else:raise TimeoutError("Initialization timeout")
            yield state
        finally:
            if p.poll() is None:
                try:
                    r=read()
                    if r.get("profile")!=profile:raise RuntimeError("QA session changed")
                    if profile.startswith("fixture-"):
                        # A world encounter can raise a second dialog before the
                        # last snapshot reaches the host. Only disposable QA
                        # sessions can retry shutdown from that new boundary.
                        for attempt in range(3):
                            try:
                                ask("quit",rev=ask("observe")["rev"])
                                break
                            except RuntimeError as e:
                                if "stale state" not in str(e) or attempt==2:raise
                    elif r["phase"] in ("ready","birth"):ask("quit")
                    else:print("Paused QA at",r,flush=True)
                except Exception as e: print("QA shutdown:",e,flush=True)
                p.wait(30)
            assert p.returncode==0,p.returncode


def facts():
    s=ask("inspect")
    p=s["player"]
    assert p["skills"] and "unit" not in p
    return [s["zone"],s["depth"],s["turn"],p["name"],p["level"],p["hp"],p["x"],p["y"],p["descriptor"]["subclass"]]


def integrity(profile):
    db=sqlite3.connect(WORK/profile/"battle.sqlite3")
    assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert db.execute("PRAGMA journal_mode").fetchone()[0]=="wal"
    sessions=db.execute("select session,events,fault from sessions").fetchall()
    for sid,n,f in sessions:
        count,top=db.execute("select count(*),max(seq) from events where session=?",(sid,)).fetchone()
        assert count==n and (not count or count==top) and not f,(n,count,top,f)
    assert not db.execute("select unit from (select data->>'$.unit' unit from events where kind='profile' group by 1 having count(distinct data->>'$.name')>1)").fetchall()
    db.close()


def regression():
    for hero,group in (("Berserker","Warrior"),("Alchemist","Mage")):
        profile=f"check-{hero}-{STAMP}"
        name="Test"+hero
        with engine(profile,name) as r:
            assert r["phase"]=="birth"
            opts=ask("birth-options")["options"]
            assert "Local Unlimited" in opts["permadeath"]
            assert {"parent":group,"id":hero} in opts["classes"]
            try: ask("create",**{**ARCHER,"subclass":"Archmage","class":"Mage"})
            except RuntimeError as err: assert "locked" in str(err),err
            else: raise AssertionError("Unexpected unlock")
            do("create",**{**ARCHER,"subclass":hero,"class":group,"permadeath":"Adventure"})
            before=facts()
            assert before[-1]==hero
            r=do("act",verb="wait")
            assert r["actions"]>=1,r
            try: ask("act",verb="wait",rev=0)
            except RuntimeError as err: assert "stale" in str(err),err
            else: raise AssertionError("Accepted stale command")
            do("save")
            before=facts()
        save=WORK/profile/"home/T-Engine/4.0/tome/save"/name.lower()/"game.teag"
        with zipfile.ZipFile(save) as z: assert z.testzip() is None
        with engine(profile,name,True) as state:
            after=facts()
            assert before==after,(before,after)
            do("act",verb="wait")
        integrity(profile)
        save_report(hero,{"birth":True,"reload":after,"blocked_combo":True,"stale_rejected":True,"profile":profile})


def bench(profile,name,stress=0,count=1500,repeat=7):
    # Test on an isolated copy of a quiet in-game save. No input injection or
    # fabricated combat. Compare the host's public single-action protocol.
    dest="speed-"+STAMP
    shutil.copytree(WORK/valid_name(profile)/"home",WORK/dest/"home")
    with engine(dest,name,True):
        def sample(mode,count):
            interactive=mode=="interactive"
            do("show",value=interactive)
            do("record",value=mode!="bare")
            r=ask("observe")
            t=time.perf_counter()
            if interactive:
                for i in range(count):
                    s=do("act",verb="wait")
                    if s["phase"]!="ready":break
            else:
                s=do("run",task="wait",limit=count,danger=.8)
            dt=time.perf_counter()-t
            actions=s["actions"]-r["actions"]
            assert actions==count and s["phase"]=="ready",s
            return actions/dt
        sample("bare",40)
        rates={m:[] for m in ("interactive","bare","full")}
        for i in range(repeat):
            for mode in (list(rates) if i%2==0 else list(rates)[::-1]):
                rates[mode].append(sample(mode,80 if mode=="interactive" else count))
        latency=[]
        for _ in range(10):
            ask("run",task="wait",limit=1500,danger=.8)
            time.sleep(.03)
            t=time.perf_counter()
            s=do("pause")
            latency.append((time.perf_counter()-t)*1000)
            assert s["phase"]=="ready"
        before=ask("observe")["actions"]
        assert do("step")["actions"]==before+1
        med={m:median(v) for m,v in rates.items()}
        save_report("wait",dict(median=med,samples=rates,fast_count=count,repeat=repeat,pause_ms=latency,full_vs_bare=med["full"]/med["bare"],
                    full_vs_interactive=med["full"]/med["interactive"],profile=dest))
        if stress:
            do("record",value=True)
            do("show",value=False)
            start=ask("observe")
            latencies,backlog,queries,errors=[],[],[],[]
            stop=threading.Event()
            def browser():
                try:
                    next_query=0
                    while not stop.is_set():
                        at=time.perf_counter()
                        web=read("state")
                        latencies.append((time.perf_counter()-at)*1000)
                        backlog.append(web["metrics"]["backlog"])
                        if at>next_query:
                            t=time.perf_counter()
                            read("summary")
                            queries.append((time.perf_counter()-t)*1000)
                            next_query=at+1
                        stop.wait(max(0,.25-(time.perf_counter()-at)))
                except Exception as e:errors.append(str(e))
            reader=threading.Thread(target=browser,daemon=True)
            reader.start()
            t=time.perf_counter()
            try:
                steps=0
                while steps<stress:
                    r=do("run",task="wait",limit=min(stress-steps,4000),danger=.8,stopEnemy=True)
                    steps=r["actions"]-start["actions"]
                    if r["reason"]!="budget" or r["phase"]!="ready":break
                elapsed=time.perf_counter()-t
                end=read("state")
                until=time.monotonic()+10
                while end["metrics"]["backlog"] and time.monotonic()<until:
                    time.sleep(.05)
                    end=read("state")
            finally:
                stop.set()
                reader.join(6)
            save_report("sustained",dict(actions=steps,seconds=elapsed,aps=steps/elapsed,
                ticks=r["ticks"]-start["ticks"],game_turns=(r["turn"]-start["turn"])/10,
                reads=len(backlog),max_backlog=max(backlog),end_backlog=end["metrics"]["backlog"],
                state_ms=median(latencies),max_summary_ms=max(queries or [0]),errors=errors,
                resident_mb=end["metrics"]["ram"],profile=dest))
            assert not errors and not end["metrics"]["backlog"] and steps==stress
    integrity(dest)
    if stress:
        with sqlite3.connect(WORK/dest/"battle.sqlite3") as db:
            count=db.execute("SELECT count(distinct action) FROM events WHERE kind='action' AND action>?",
                             (start["actions"],)).fetchone()[0]
            assert count==stress,(count,stress)
        save_report("integrity",dict(continuous_sequences=True,actions_verified=count,sqlite="ok"))


def fov_test():
    dest=f"fixture-{STAMP}-fov"
    shutil.copytree(WORK/"firstmap",WORK/dest/"home")
    (WORK/dest/".disposable").touch()
    with engine(dest,"Voyager",True):
        r=do("run",task="explore",limit=500,profile=True,verify=True)
        s=ask("observe")
        cost=s["cost"]
        assert cost["detail"]["checks"]>=100 and r["reason"] not in ("error","disconnected")
        save_report("fov",dict(actions=s["actions"],cost=cost,reason=r["reason"],profile=dest))
    integrity(dest)


def movement(profile,name):
    """Paired A/B measurements on the same two already known empty cells."""
    dest="movement-"+STAMP
    shutil.copytree(WORK/valid_name(profile)/"home",WORK/dest/"home")
    with engine(dest,name,True):
        s=ask("observe",map=True)
        p=s["player"]
        x,y=p["x"],p["y"]
        assert not s["visible"]
        grid=s["map"]["rows"]
        direction=next(d for d,dx,dy in ((4,-1,0),(6,1,0),(2,0,1),(8,0,-1))
                       if 0<=x+dx<len(grid[0]) and 0<=y+dy<len(grid) and grid[y+dy][x+dx]==".")
        def sample(mode,count):
            do("show",value=mode=="interactive")
            do("record",value=mode!="bare")
            r=ask("observe")
            steps=[dict(verb="move",dir=direction),dict(verb="move",dir=10-direction)]*(count//2)
            t=time.perf_counter()
            if mode=="interactive":
                for step in steps:
                    state=do("act",**step)
                    assert state["phase"]=="ready",state
            else:
                state=do("run",task="sequence",steps=steps,limit=count)
            dt=time.perf_counter()-t
            q=ask("observe")
            assert state["actions"]-r["actions"]==count and q["phase"]=="ready",state
            assert (q["player"]["x"],q["player"]["y"])==(x,y) and not q["visible"]
            return count/dt
        sample("full",20)
        rates={"bare":[],"full":[],"interactive":[]}
        for _ in range(3):rates["interactive"].append(sample("interactive",40))
        for i in range(10):
            for mode in (("bare","full") if i%2==0 else ("full","bare")):
                rates[mode].append(sample(mode,400))
        med={k:median(v) for k,v in rates.items()}
        save_report("movement",dict(median=med,samples=rates,full_vs_bare=med["full"]/med["bare"],
                full_vs_interactive=med["full"]/med["interactive"],profile=dest))
    integrity(dest)


CASES={"explore":("firstmap","Voyager",200),"boss":("bill","Voyager",14),
       "dense":("dense","Voyager",28),"transition":("kor","Voyager",1)}


def scenarios(repeat,cases):
    results=[]
    for i in range(repeat):
        for label in cases:
            folder,hero,limit=CASES[label]
            for mode in (["interactive","bare","full"] if i%2==0 else ["full","bare","interactive"]):
                dest=f"fixture-{STAMP}-{label[0]}{mode[0]}{i}"
                shutil.copytree(WORK/folder,WORK/dest/"home")
                (WORK/dest/".disposable").touch()
                with engine(dest,hero,True) as initial:
                    assert initial["phase"]=="ready",initial
                    do("show",value=mode=="interactive")
                    do("record",value=mode!="bare")
                    s=ask("observe")
                    t=time.perf_counter()
                    opts=dict(task="explore" if label=="explore" else "fight",boss=True,bossSteps=limit,exit=True,
                              focus="Bill the Stone Troll",heal=.84,rareSteps=limit,eliteSteps=limit)
                    for _ in range(limit if mode=="interactive" else 1):
                        if label=="transition":
                            r=do("act",verb="stairs") if mode=="interactive" else do("run",task="sequence",steps=[{"verb":"stairs"}],limit=1)
                            assert r["zone"]!=s["zone"],r
                            break
                        r=do("run",limit=1 if mode=="interactive" else limit,**opts)
                        if r["reason"]!="budget" or r["phase"]!="ready":break
                    dt=time.perf_counter()-t
                    steps=r["actions"]-s["actions"]
                    final=ask("observe")
                    results.append(dict(case=label,mode=mode,rep=i,actions=steps,seconds=dt,
                                       aps=steps/dt,reason=r["reason"],zone=r["zone"],profile=dest,
                                       fast_ms=final["activeMs"]-s["activeMs"],last_cost=final.get("cost")))
                    REPORT["trials"]=results
                    save_report("last",results[-1])
                integrity(dest)
    for case in cases:
        field="seconds" if case=="transition" else "aps"
        save_report(case,{mode:median(row[field] for row in results if row["mode"]==mode and row["case"]==case)
                            for mode in ("interactive","bare","full")})


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--bench",nargs=2,metavar=("PROFILE","NAME"))
    ap.add_argument("--move",nargs=2,metavar=("PROFILE","NAME"))
    ap.add_argument("--port",type=int,default=PORT)
    ap.add_argument("--scenes",type=int)
    ap.add_argument("--stress",type=int,default=0)
    ap.add_argument("--count",type=int,default=1500)
    ap.add_argument("--repeat",type=int,default=7)
    ap.add_argument("--verify-fov",action="store_true")
    ap.add_argument("--cases",nargs="+",choices=list(CASES),default=list(CASES))
    args=ap.parse_args()
    PORT=args.port
    OUT.mkdir(parents=True)
    print(OUT,flush=True)
    if args.scenes: scenarios(args.scenes,args.cases)
    elif args.verify_fov: fov_test()
    elif args.move: movement(*args.move)
    elif args.bench: bench(*args.bench,stress=args.stress,count=args.count,repeat=args.repeat)
    else: regression()

