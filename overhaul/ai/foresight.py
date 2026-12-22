"""Try a decision in isolated ToME instances. Only a verified candidate reaches the main player."""
import argparse
from contextlib import contextmanager,ExitStack
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.request import urlopen

from ai import WORK,HERE,call,valid_name
from battle import check,number,preset
from checkpoints import atomic,locate,now
from paired import digest,fingerprint,marker,public_snapshot,safe
from resume_field import unpack
from save_points import verify

clock=time.perf_counter


def view(s):
    p=s["player"]
    return dict(public_snapshot(s),phase=s["phase"],shield=p["shield"],dieAt=p["dieAt"],speed=p["speed"],
                visible=sorted(s["visible"],key=lambda o:(o["x"],o["y"],o["name"])),gold=p["gold"],
                maxLoad=p["maxLoad"],winner=bool(s.get("winner")))


def changed(first,second):
    return [k for k in first if digest(first[k])!=digest(second.get(k))]


def fraction(p):
    return (p["hp"]-p["dieAt"])/max(1,p["maxhp"]-p["dieAt"])


def state_info(s):
    p=s["player"]
    return dict(area=marker(s),phase=s["phase"],turn=s["turn"],actions=s["actions"],rev=s["rev"],
                hp=p["hp"],shield=p["shield"],fraction=round(fraction(p),5),pos=[p["x"],p["y"]],
                visible=[[v["name"],v["x"],v["y"],v["hp"]] for v in s["visible"]],
                cooldowns={t["id"]:t["cooldown"] for t in p["skills"] if t["cooldown"]},
                castReceipt=s.get("castReceipt"),key=digest(view(s)))


def validate(plan):
    check(isinstance(plan,dict) and set(plan)-{"minBossDistance"}=={"minLife","maxLoss","choices"},"Unknown or missing plan field")
    distance=plan.get("minBossDistance",0)
    check(type(distance)==int and 0<=distance<=10,"Invalid boss clearance")
    check(number(plan["minLife"],.45,1) and number(plan["maxLoss"],0,.3),"Invalid survival limits")
    choices=plan["choices"]
    check(isinstance(choices,list) and 1<=len(choices)<=6,"Provide 1 to 6 alternatives")
    for c in choices:
        check(isinstance(c,dict) and isinstance(c.get("label"),str) and 0<len(c["label"])<=96,"Missing label")
        v=c.get("verb")
        if v=="skill":
            check(set(c)=={"label","verb","skill","aim"} and isinstance(c["skill"],str)
                  and c["aim"] in ("self","escape","nearest","boss"),"Unsupported targeting")
        elif v=="move":
            check(set(c)=={"label","verb","dir"} and type(c["dir"])==int and c["dir"] in (1,2,3,4,6,7,8,9),"Bad step")
        else:check(v=="wait" and set(c)=={"label","verb"},"Unsupported alternative")


def candidate(s,c):
    p=s["player"]
    order=dict(cmd="act",verb=c["verb"])
    if c["verb"]=="move":
        d=c["dir"]
        x,y=p["x"]+(d-1)%3-1,p["y"]+1-(d-1)//3
        rows=s["map"]["rows"]
        if y<0 or y>=len(rows) or x<0 or x>=len(rows[y]) or rows[y][x] in "# ~":return
        if any(v["x"]==x and v["y"]==y for v in s["visible"]):return
        order["dir"]=d
    if c["verb"]=="skill":
        t=next((v for v in p["skills"] if v["id"]==c["skill"]),None)
        if not t or t["mode"]!="activated" or t["cooldown"] or t.get("short") or t.get("blocked"):return
        order["skill"]=t["id"]
        if t["id"]=="T_HEADSHOT" and c["aim"] in ("self","escape"):return
        if c["aim"]=="self":order["self"]=True
        elif c["aim"]=="escape":
            if not t.get("landing"):return
            order.update(x=t["landing"]["x"],y=t["landing"]["y"])
        else:
            pool=[v for v in s["visible"] if v["hostile"] and (c["aim"]!="boss" or v.get("rank",0)>=4)]
            if t["id"]=="T_HEADSHOT":pool=[v for v in pool if v.get("headshot")]
            if not pool:return
            foe=min(pool,key=lambda v:(max(abs(v["x"]-p["x"]),abs(v["y"]-p["y"])),v["x"],v["y"]))
            order.update(x=foe["x"],y=foe["y"])
    return order


def unsafe(start,end,plan,c,order):
    if end["phase"]!="ready":return end["phase"]
    if marker(end)!=marker(start):return "area-change"
    if end["actions"]!=start["actions"]+1:return "action-count"
    if c["verb"]=="skill":
        cast=end.get("castReceipt") or {}
        if cast.get("skill")!=order.get("skill") or cast.get("confirmed") is not True:return "skill-unconfirmed"
    p,q=start["player"],end["player"]
    policy=preset(p["descriptor"]["subclass"]).get("battle",{})
    if fraction(q)<max(plan["minLife"],policy.get("danger",.45)):return "low-life"
    if fraction(p)-fraction(q)>plan["maxLoss"]:return "damage"
    if q["resources"].get("air",{}).get("suffocating"):return "air"
    if q["load"]>q["maxLoad"]:return "load"
    for v in end["visible"]:
        if v["hostile"] and v.get("rank",0)>=4:
            if max(abs(q["x"]-v["x"]),abs(q["y"]-v["y"]))<plan.get("minBossDistance",0):
                return "boss-near"
    if c.get("aim")=="escape" and (q["x"],q["y"])!=(order["x"],order["y"]):return "missed-landing"
    if c["verb"]=="move" and (q["x"],q["y"])==(p["x"],p["y"]):return "did-not-move"
    if end.get("reason") in ("manual","paused","fault","error","unseen-hit","impaired","frozen"):return end["reason"]


def api(port,key):
    with urlopen(f"http://127.0.0.1:{port}/api/{key}",timeout=3) as response:
        return json.load(response)


class Engine:
    def __init__(self,profile,port):
        self.profile,self.port,self.session=profile,port,None

    def ready(self,process):
        deadline=clock()+90
        while clock()<deadline:
            if process.poll() is not None:raise RuntimeError("Check "+self.profile+"/host.log")
            try:s=api(self.port,"status")
            except OSError:
                time.sleep(.08)
                continue
            if s["profile"]!=self.profile or s.get("fault"):raise RuntimeError("Engine mismatch or fault")
            if s["phase"] in ("ready","birth","dialog"):
                self.session=api(self.port,"state")["session"]
                return self.observe()
            time.sleep(.05)
        raise TimeoutError(self.profile)

    def observe(self):
        if not self.session:raise RuntimeError("Missing game session")
        return call("inspect",self.port,map=True,session=self.session)

    def act(self,s,order,seed):
        start=clock()
        r=call("perform",self.port,rev=s["rev"],session=self.session,order=dict(order,syncSeed=seed),timeout=10)
        result=self.observe()
        if result["rev"]!=r["rev"]:raise RuntimeError("Concurrent action")
        self.receipt=r.get("pairedReceipt")
        if not self.receipt:raise IOError("Missing paired result")
        return result,round(clock()-start,5)


@contextmanager
def clone(src,meta,profile,port,key):
    valid_name(profile)
    if (WORK/f"{port}.key").exists():raise RuntimeError(f"Port {port} in use")
    root=WORK/profile
    root.mkdir()
    unpack(src,meta,root/"home")
    if profile.startswith("fixture-"):(root/".disposable").touch()
    with (root/"host.log").open("wb") as log:
        proc=subprocess.Popen([sys.executable,"-B",str(HERE/"ai.py"),"load","--name",meta["character"],
                               "--profile",profile,"--port",str(port)],stdout=log,stderr=log,
                               env=dict(os.environ,TOME_AI_PAIR=key,TOME_AI_PROFILE_BUILD="0"),
                               creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        engine=Engine(profile,port)
        try:
            yield engine,proc
        finally:
            if proc.poll() is None:
                if not engine.session:engine.ready(proc)
                status=api(port,"status")
                if status["profile"]!=profile:raise RuntimeError("Profile changed")
                if status["phase"]!="ready" and not profile.startswith("fixture-"):
                    raise RuntimeError(f"Main player paused on port {port}")
                for retry in range(3):
                    try:
                        call("quit",port,session=engine.session,rev=engine.observe()["rev"])
                        break
                    except RuntimeError as e:
                        if "stale state" not in str(e) or not profile.startswith("fixture-") or retry==2:raise
                proc.wait(35)
            if proc.returncode:raise RuntimeError(f"Engine exit {proc.returncode}")

def same_input(a,b):
    return (a["rev"],a["actions"],view(a))==(b["rev"],b["actions"],view(b))


def trial(args,src,meta,plans,r,out,stamp):
    leadprofile=("trial-main-" if args.keep else "fixture-main-")+stamp
    r["lead"]=leadprofile
    key=secrets.token_hex(32)
    with clone(src,meta,leadprofile,args.port,key) as (main,process), ExitStack() as standby:
        start=clock()
        scout=None
        launched=0
        base=None
        history=[]
        for n,plan in enumerate(plans):
            since=clock()
            seed=(r["seed"]+n*0x1E3779B1) % (2**31)
            d=dict(index=n,seed=seed,attempts=[],status="testing")
            r["decisions"].append(d)
            seen=set()
            for i,c in enumerate(plan["choices"]):
                rec=dict(label=c["label"],index=i)
                d["attempts"].append(rec)
                if base is not None:
                    order=candidate(base,c)
                    if not order or digest(order) in seen:
                        rec["rejected"]="unavailable" if not order else "duplicate"
                        continue
                rec["warm"]=scout is not None
                if scout is None:
                    timer=clock()
                    name=f"fixture-a{launched}-{stamp}"
                    launched+=1
                    scout,probe=standby.enter_context(clone(src,meta,name,args.port+1,key))
                    if base is None:
                        base=main.ready(process)
                        if base["phase"]!="ready" or base["zone"]=="wilderness":
                            return "not-in-combat-area"
                        r["start"]=state_info(base)
                        r["leadReadySeconds"]=round(clock()-start,4)
                        print("main ready",r["leadReadySeconds"],r["start"]["hp"],flush=True)
                    s=scout.ready(probe)
                    rec["loadSeconds"]=round(clock()-timer,4)
                    rec["profile"]=name
                    if history:
                        # Rebuild a rejected branch by replaying the verified
                        # prefix. Never skip a boundary or replay on the main.
                        replay=clock()
                        for k,h in enumerate(history):
                            if digest(view(s))!=h["before"]:
                                rec["replayMismatch"]=k
                                return "replay-mismatch"
                            s,_=scout.act(s,h["order"],h["seed"])
                            if digest(view(s))!=h["after"] or scout.receipt!=h["receipt"]:
                                rec["replayMismatch"]=k
                                return "replay-mismatch"
                        rec["replaySeconds"]=round(clock()-replay,5)
                else:
                    rec.update(profile=scout.profile,loadSeconds=0)
                    s=scout.observe()
                d["start"]=state_info(base)
                rec["start"]=state_info(s)
                diff=changed(view(base),view(s))
                if diff:
                    rec["different"]=diff
                    return "different-start"
                order=candidate(base,c)
                if not order or digest(order) in seen:
                    rec["rejected"]="unavailable" if not order else "duplicate"
                    continue
                if order!=candidate(s,c):return "different-target"
                seen.add(digest(order))
                rec["order"]=order
                atomic(out,r)
                try:end,rec["executionSeconds"]=scout.act(s,order,seed)
                except RuntimeError as e:
                    check_state=scout.observe()
                    if check_state["actions"]!=s["actions"] or check_state["phase"]!="ready":raise
                    rec["rejected"]="action-refused"
                    rec["error"]=str(e)[:240]
                    standby.close()
                    scout=None
                    continue
                rec["end"]=state_info(end)
                danger=unsafe(s,end,plan,c,order)
                if danger:rec["rejected"]=danger
                print("probe",n,i,rec.get("rejected","accepted"),rec["end"]["hp"],rec["loadSeconds"],flush=True)
                if danger:
                    standby.close()
                    scout=None
                    continue
                live=main.observe()
                if not same_input(live,base):return "main-changed"
                if fingerprint()!=r["version"]:return "version-changed"
                # A timeout or discrepancy after this durable entry never
                # resends a main command. The primary can have spent energy.
                d["committing"]=i
                atomic(out,r)
                actual,d["executionSeconds"]=main.act(live,order,seed)
                d["mainEnd"]=state_info(actual)
                d["different"]=changed(view(end),view(actual))
                if main.receipt!=scout.receipt:d["different"].append("settlement-or-draw-count")
                if d["different"] or unsafe(live,actual,plan,c,order):
                    d["status"]="diverged"
                    return "diverged"
                d["status"]="matched"
                history.append(dict(before=d["start"]["key"],after=d["mainEnd"]["key"],order=order,seed=seed,receipt=main.receipt))
                base=actual
                break
            else:
                d["unchanged"]=same_input(main.observe(),base)
                d["status"]="exhausted"
                d["wallSeconds"]=round(clock()-since,5)
                return "exhausted" if d["unchanged"] else "main-changed"
            d["wallSeconds"]=round(clock()-since,5)
            atomic(out,r)
        return "matched"


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("save")
    ap.add_argument("--orders",required=True,type=Path)
    ap.add_argument("--port",default=17646,type=int)
    ap.add_argument("--seed",type=int)
    ap.add_argument("--keep",action="store_true",help="Save the new independent main profile at exit")
    args=ap.parse_args()
    t=clock()
    if args.seed is None:args.seed=secrets.randbelow(2**31)
    if not 0<=args.seed<2**31 or not 1024<=args.port<65535:ap.error("Invalid seed or port")
    folder,_=locate(args.batch)
    plan=json.loads(args.orders.read_text("utf-8-sig"))
    plans=plan if isinstance(plan,list) else [plan]
    if not 1<=len(plans)<=32:ap.error("Provide between 1 and 32 decision steps")
    for item in plans:validate(item)
    src=folder/"saves"/(safe(args.save)+".zip")
    meta=verify(src)
    stamp=now().strftime("%y%m%d-%H%M%S-%f")
    out=folder/"lookahead"/(stamp+".json")
    out.parent.mkdir(exist_ok=True)
    r=dict(signature=meta["signature"],source=args.save,seed=args.seed,version=fingerprint(),
           controller=digest(Path(__file__).read_text("utf8")),plan=plan,keep=args.keep,decisions=[],
           started=now().isoformat(),status="testing",needsCodex=True)
    print(out,flush=True)
    atomic(out,r)
    try:
        r["status"]=trial(args,src,meta,plans,r,out,stamp)
        r["needsCodex"]=r["status"]!="matched"
    except Exception as e:
        r.update(status="fault",error=str(e)[:450])
        raise
    finally:
        r.update(ended=now().isoformat(),totalSeconds=round(clock()-t,4))
        atomic(out,r)
        print(r["status"],sum(d["status"]=="matched" for d in r["decisions"]),r["totalSeconds"],flush=True)
    return 2 if r["needsCodex"] else 0


if __name__=="__main__":raise SystemExit(main())
