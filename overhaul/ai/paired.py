"""Same-build, same-save real-time comparisons. No telemetry is read by the player."""
import argparse
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import hashlib
import json
import math
import os
import re
import time
import zipfile
import ai
import mission
import expedition
from checkpoints import HERE,ROOT,locate,read,atomic,exclusive,now
from expedition import Expedition,enemies,marker,summarize
from save_points import verify

def safe(s):
    if not re.fullmatch("[A-Za-z0-9_-]{1,60}",s):raise ValueError("Invalid case name")
    return s

def fingerprint():
    h=hashlib.sha256()
    for path in sorted([HERE/f for f in ("paired.py","mission.py","ai.py","expedition.py","battle.py","growth.py","supplies.py","voyage.py","campaign.py")]
                       +list((HERE/"policies").glob("*.json"))+list((HERE/"lua").glob("*.lua"))
                       +[HERE/f for f in ("ai_bridge.c","hooks.py","build_ai.py","paired_rng.inc","sync_guard.py",
                                          "occupied.inc","native_vision.py","rng_trace.inc")]):
        h.update(path.name.encode()+b"\0"+path.read_bytes())
    return h.hexdigest()

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def trial_path(folder,profile):
    safe(profile)
    if not profile.startswith("trial-"):raise ValueError("Use independent trial profiles")
    return folder/"paired"/profile

def extract(folder,snapshot,profile):
    root=trial_path(folder,profile)
    home=ai.WORK/profile/"home"
    if root.exists() or home.exists():raise FileExistsError(profile)
    if home.resolve().parent.parent!=ai.WORK.resolve():raise ValueError("Unexpected profile path")
    src=folder/"saves"/(safe(snapshot)+".zip")
    meta=verify(src)
    home.mkdir(parents=True)
    with zipfile.ZipFile(src) as z:
        for name,expected in meta["files"].items():
            dst=(home/name).resolve()
            if not dst.is_relative_to(home.resolve()):raise ValueError(name)
            if dst.exists():raise FileExistsError(dst)
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(z.read("home/"+name))
            if hashlib.sha256(dst.read_bytes()).hexdigest()!=expected:raise IOError(dst)
    root.mkdir(parents=True)
    atomic(root/"source.json",dict(snapshot=snapshot,signature=meta["signature"],profile=profile,
           loadedAt=now().isoformat(),character=meta["character"]))
    print(profile,snapshot,meta["signature"][:16])

def public_state(a):
    return public_snapshot(a.m.observe(True))

def public_snapshot(s):
    p=s["player"]
    slots=sorted((o.get("slot",""),o["name"]) for o in p["gear"] if o["worn"])
    return dict(area=marker(s),turn=s["turn"],position=[p["x"],p["y"]],level=p["level"],name=p["name"],
        hero=p["descriptor"],health=[p["hp"],p["maxhp"]],xp=p["xp"],load=p["load"],known=s["map"]["known"],
        terrain=digest(s["map"]["rows"]),gear=slots,pack=sorted(o["name"] for o in p["gear"] if not o["worn"]),
        talents=sorted((t["id"],t["rank"],t["cooldown"],t.get("active")) for t in p["skills"]),
        points=[p[k] for k in ("statPoints","classPoints","genericPoints","categoryPoints")],
        resources=p["resources"],effects=p.get("effects",{}),quests=sorted((q["id"],q["status"]) for q in s["quests"]))

def clock_ms():
    return time.time_ns()/1e6

@contextmanager
def meters(stats):
    orig=ai.call
    def measured(cmd,port=ai.DEFAULT_PORT,**kwargs):
        t=time.perf_counter()
        try:return orig(cmd,port,**kwargs)
        finally:
            k=cmd if cmd!="perform" else kwargs["order"].get("task",kwargs["order"].get("verb",cmd))
            x=stats.setdefault(k,dict(count=0,ms=0))
            x["count"]+=1
            x["ms"]=round(x["ms"]+(time.perf_counter()-t)*1000,4)
    ai.call=mission.call=expedition.call=measured
    try:yield
    finally:ai.call=mission.call=expedition.call=orig

def summary(a):
    s=a.state
    p=s["player"]
    out=dict(at=marker(s),hp=round(p["hp"],1),maxhp=round(p["maxhp"],1),known=s["map"]["known"],
                points=[v for v in a.m.points() if not v[0].startswith("door")][:10],phase=s["phase"],reason=s["reason"],
                threats=[(e["name"],e["x"],e["y"],round(e["hp"])) for e in enemies(s)],
                effects=list(p["effects"]),actions=s["actions"],dialog=s.get("dialog"),lines=s["lines"][-3:])
    if s.get("castReceipt"):out["castReceipt"]=s["castReceipt"]
    if s["phase"]=="ready" and (out["threats"] or s["reason"] in ("low-life","tactics","impaired","unseen-hit","projectile","frozen")):
        brief=a.m.observe(True)
        if brief["rev"]==s["rev"]:
            u=brief["player"]
            out["position"]=[u["x"],u["y"]]
            out["resources"]={k:round(v["current"],1) for k,v in u.get("resources",{}).items()
                              if k!="air" and type(v.get("current")) in (int,float)}
            out["blocked"]={t["id"]:t.get("cooldown") or t.get("short") or t.get("blocked") for t in u.get("skills",[])
                            if t.get("cooldown") or t.get("short") or t.get("blocked")}
            out["jumpDistance"]=next((t["jumpDistance"] for t in u.get("skills",[]) if "jumpDistance" in t),None)
            choices={t["id"]:t["landing"] for t in u.get("skills",[]) if t.get("landing")}
            if choices:out["landings"]=choices
            if any(t["id"]=="T_HEADSHOT" for t in u.get("skills",[])) and "T_HEADSHOT" not in out["blocked"]:
                targets=[[v["x"],v["y"]] for v in enemies(brief) if v.get("headshot")]
                if targets:out["headshotTargets"]=targets
                else:out["blocked"]["T_HEADSHOT"]="no-visible-mark-in-range"
            out["available"]=[t["id"] for t in u.get("skills",[]) if t["id"] not in out["blocked"]
                              and t.get("mode")=="activated"][:24]
            if s.get("lastDanger",{}).get("at")==s["actions"]:out["alarm"]=s["lastDanger"]
    if s.get("overload"):out["overload"]=s["overload"]
    return out

def mark(a,m,key,stamp=None):
    if key in m["marks"]:return
    s=a.state
    m["marks"][key]=dict(wall=round(((stamp or clock_ms())-m["sent"])/1000,6),
            gameBatch=round((s["activeMs"]-m["baseActive"])/1000,6),
            turns=round((s["turn"]-m["start"]["turn"])/10,2),
            actions=s["actions"]-m["baseActions"],interventions=len(m["waits"]),
            waitEstimate=round(sum(w["estimatedCodex"] for w in m["waits"]),6),
            at=marker(s),known=s["map"]["known"],hp=s["player"]["hp"],level=s["player"]["level"])

class OrderInterrupted(RuntimeError):
    def __init__(self,reason,pending):
        self.reason=reason
        self.pending=pending
        super().__init__(reason)


def answer(a,orders):
    # Only explicit public verbs may be issued. Never replay after a failed revision.
    origin=marker(a.state)
    for i,row in enumerate(orders):
        if i:
            if a.state.get("overload"):raise OrderInterrupted(a.state["reason"],orders[i:])
            reason=a.state["reason"]
            if reason in ("paused","manual","time-limit","low-life","air","withdraw","passage-risk"):
                raise OrderInterrupted(reason,orders[i:])
            if a.state["phase"]=="dialog" and row.get("op") not in ("choose","chest","dialog"):
                raise OrderInterrupted("choice",orders[i:])
            if "expectArea" not in row and marker(a.state)!=origin:raise OrderInterrupted("zone-changed",orders[i:])
        moving=row.get("op")=="act" and row.get("verb") in ("move","walk")
        waiting=row.get("op")=="rest" or row.get("op")=="act" and row.get("verb") in ("wait","rest")
        if moving or (i and waiting):
            p=a.state["player"]
            if "EFF_FROZEN" in p.get("effects",{}):raise OrderInterrupted("frozen",orders[i:])
            if i:
                death=p.get("dieAt",0)
                danger=a.policy.get("battle",{}).get("danger",.45)
                if p["hp"]-death<danger*max(1,p["maxhp"]-death):raise OrderInterrupted("low-life",orders[i:])
                if waiting and enemies(a.state):raise OrderInterrupted("enemy",orders[i:])
                if waiting and (a.state["reason"] in ("projectile","unseen-hit","passage-risk")
                                or p.get("ground")=="unstable sand tunnel"):
                    raise OrderInterrupted("unsafe",orders[i:])
                if any(k in p.get("effects",{}) for k in ("EFF_CONFUSED","EFF_BLINDED","EFF_PINNED","EFF_SLEEP")):
                    raise OrderInterrupted("impaired",orders[i:])
        if row.get("expectArea",marker(a.state))!=marker(a.state):raise ValueError("Area changed")
        order=dict(row)
        order.pop("expectArea",None)
        op=order.pop("op")
        if op=="act":a.act(order.pop("verb"),**order)
        elif op=="first-ready":
            ids=order.get("skills")
            if not isinstance(ids,list) or not 1<=len(ids)<=16 or not all(isinstance(i,str) for i in ids):
                raise ValueError("Supply 1-16 skill ids in priority order")
            view=a.m.observe(True)
            if view["rev"]!=a.state["rev"] or view["phase"]!="ready":raise ValueError("State changed")
            usable={t["id"] for t in view["player"]["skills"] if t.get("mode")=="activated"
                    and not t.get("cooldown") and not t.get("short") and not t.get("blocked")}
            chosen=next((k for k in ids if k in usable),None)
            if not chosen:raise ValueError("No requested skill passed cooldown and cost checks")
            target={k:order[k] for k in ("self","x","y","targets") if k in order}
            a.act("skill",skill=chosen,**target)
        elif op=="choose":
            if not a.choose(order["pattern"]):raise ValueError("No matching choice")
        elif op=="dodge":a.dodge()
        elif op=="recover":a.recover_control()
        elif op=="approach":a.approach_hint()
        elif op=="fight":a.run("fight",limit=order.get("limit",30))
        elif op=="rest":a.run("rest",limit=order.get("limit",80))
        elif op=="clear":a.clear()
        elif op=="dialog":a.decide_dialog()
        elif op=="prepare":a.prepare()
        elif op=="upgrade":a.upgrade()
        elif op=="refit":
            if not a.refit(**order):raise OrderInterrupted(a.state["reason"],orders[i+1:])
        elif op=="chest":
            if (a.state.get("dialog") or {}).get("kind")!="mod.dialogs.ShowEquipInven" or "transmogrification" not in a.state["dialog"].get("title","").lower():
                raise ValueError("Review the active chest first")
            a.chest()
            a.act("key","transition",key="EXIT")
        elif op=="offload":a.offload()
        elif op=="inscribe":
            from supplies import inscribe
            if not inscribe(a):raise RuntimeError("No eligible inscription")
        elif op=="treat":
            from supplies import treat
            if not treat(a,order.get("turns",0)):raise RuntimeError("Treatment interrupted")
        elif op=="supply":
            from supplies import supply
            if not supply(a):raise RuntimeError("No supply action available")
        elif op=="withdraw":
            if not a.withdraw():raise RuntimeError("Withdrawal interrupted")
        elif op=="water-gear":
            if not a.water_gear(order.get("restore",False)):raise RuntimeError("No safe breathing gear change")
        else:raise ValueError(op)

def down(s):
    return [(pt["name"],pt["x"],pt["y"]) for pt in s["map"]["points"] if expedition.descent(pt)]

def treasure(s):
    return [pt for pt in s["map"]["points"] if pt["symbol"]=="*" and "chest" in pt["name"].lower()
            and "opened" not in pt["name"].lower()]

def advance(a,m,approved=False):
    """One full sweep, optional loot, gear review, stairs and a verified save."""
    area=m["start"]["area"]
    local=m["mode"]=="local"
    for i in range(100):
        s=a.state
        if a.book.get("halt"):return "time-limit"
        if s.get("winner") or s["reason"] in ("paused","manual"):return s["reason"]
        if marker(s)!=area:
            if "readyToLeave" not in m["marks"]:return "unexpected-transition"
            if "entered" not in m["marks"]:
                v=next((v for v in reversed(a.book["visits"]) if v["origin"]==area),{})
                mark(a,m,"entered",datetime.fromisoformat(v["at"]).timestamp()*1000 if v else None)
            if s["phase"]=="dialog":
                if local and a.decide_dialog():continue
                return "arrival-choice"
            if s["phase"]!="ready":return "arrival-danger"
            if enemies(s):
                if not local or m.get("entranceCombat"):return "arrival-danger"
                m["entranceCombat"]=True
                a.run("fight",limit=48)
                if a.state["reason"] not in ("dialog","clear"):return a.state["reason"]
                continue
            if not a.save():return "save-unavailable"
            if a.state["reason"]!="saved":return "save-unconfirmed"
            mark(a,m,"saved")
            m["finish"]=public_state(a)
            return "complete"
        if s["phase"]=="dialog":
            if local and a.decide_dialog():continue
            return "choice"
        if s["phase"]!="ready":return "unavailable"
        if not m.get("prepared"):
            a.prepare()
            m["prepared"]=True
            continue
        f=a.book["floors"].get(area,{})
        if not f.get("done") or enemies(s):
            reason=s["reason"]
            if not approved:
                if reason=="low-life":
                    if local and a.stabilize():continue
                    return reason
                if reason in ("time-limit","policy-stop","tactics","combat-loop","air","path-obstructed","encumbered"):return reason
                if reason=="route-loop":
                    if not local or m.get("hints",0)>=2 or not a.approach_hint():return reason
                    m["hints"]=m.get("hints",0)+1
                    continue
                if reason in ("projectile","impaired","weapon-unavailable","frozen"):
                    if not local or not a.recover_control():return reason
                    continue
                if reason=="unseen-hit":
                    if not local or not a.incident():return reason
                    if a.state["phase"]!="ready":continue
                if reason=="unsafe":
                    if not local or enemies(s) or s["player"]["hp"]<s["player"]["maxhp"]*.8:return reason
                    a.run("fight",limit=1)
                    if a.state["reason"]!="clear":continue
            approved=False
            a.clear()
            s=a.state
            if s["reason"]=="floor-clear" and a.last.get("cleared"):mark(a,m,"first")
            if s["phase"]=="ready" and s["reason"] not in ("floor-clear","unseen-hit","route-loop","unsafe","impaired","projectile",
                    "frozen","low-life","weapon-unavailable"):
                return s["reason"]
            continue
        mark(a,m,"first")
        if a.offload() or a.upgrade():continue
        boxes=treasure(s)
        if boxes:
            if s["player"]["hp"]<.92*s["player"]["maxhp"]:return "recover-before-chest"
            target=min(boxes,key=lambda v:math.dist((v["x"],v["y"]),(s["player"]["x"],s["player"]["y"])))
            a.prepare()
            if a.state["phase"]!="ready" or enemies(a.state):continue
            a.navigate(target["x"],target["y"],"floor")
            if a.state["phase"]!="dialog" and not enemies(a.state) and target in treasure(a.state):return "blocked-chest"
            continue
        exits=down(s)
        if len(exits)!=1:return "exit-choice"
        m["beforeExit"]=dict(known=s["map"]["known"],cells=s["map"]["cells"],hp=s["player"]["hp"],
            opened=sum("chest" in n.lower() and "opened" in n.lower() for n,x,y in a.m.points()),
            missed=treasure(s),exits=exits,other=[v for v in a.m.points() if "sealed" in v[0].lower()])
        mark(a,m,"readyToLeave")
        if not a.move_on(exits[0]):return "exit-interrupted"
    return "operation-limit"

def run(folder,args,entry):
    root=trial_path(folder,args.profile)
    src=read(root/"source.json")
    progress=root/"run.json"
    m=read(progress,{})
    sent=args.sent
    if not sent or sent>entry+10 or entry-sent>30000:raise ValueError("Pass the current tool request timestamp in milliseconds")
    version=fingerprint()
    if m and (m["result"]=="complete" or m["version"]!=version or m["mode"]!=args.mode):
        raise ValueError("Use a fresh pair when changing the version, mode or completed run")
    with exclusive(root/"controller.lock"):
        stats={}
        with meters(stats):
            a=Expedition(root,args.port)
            if a.state["player"]["name"].lower()!=src["character"] or a.state["phase"] not in ("ready","dialog"):
                raise ValueError("Start at the loaded input boundary")
            if not m:
                init=public_state(a)
                if a.state["actions"] or a.state["phase"]!="ready":raise ValueError("Need untouched entrance save")
                m=dict(mode=args.mode,source=src,version=version,sent=sent,start=init,startingDigest=digest(init),
                       baseActions=a.state["actions"],baseActive=a.state["activeMs"],session=a.session,
                       waits=[],calls=[],marks={},result="running",created=now().isoformat())
            else:
                if a.session!=m["session"]:raise ValueError("Unexpected reload during measurement")
                ready=m["calls"][-1]["done"]
                if not (ready<=args.returned<=sent):raise ValueError("Need previous tool receipt timestamp")
                gap=sent-args.returned
                if not 0<=args.human<=gap:raise ValueError("Unaccounted wait")
                m["waits"].append(dict(category=args.category,reason=m["result"],estimatedCodex=(gap-args.human)/1000,
                    human=args.human/1000,returnTool=(args.returned-ready)/1000,received=args.returned,
                    sent=sent,response=args.orders))
            req=dict(sent=sent,started=entry,launchTool=(entry-sent)/1000)
            m["calls"].append(req)
            atomic(progress,m)
            start=clock_ms()
            try:
                answer(a,args.orders)
                m["result"]=advance(a,m,bool(args.orders))
            except OrderInterrupted as exc:
                m["result"]=exc.reason
                req["pending"]=exc.pending
            except (RuntimeError,ValueError,OSError,KeyError) as exc:
                m["result"]="fault"
                req["error"]=str(exc)
                a.m.state=a.m.observe()
            req.update(end=summary(a),requests=stats,service=(clock_ms()-start)/1000)
            m["last"]=req["end"]
            m["engineBatch"]=(a.state["activeMs"]-m["baseActive"])/1000
            m["stageSeconds"]={key:round(sum(h["seconds"] for h in a.book["history"] if h["category"]==key),6)
                               for key in ("floor","travel","transition","save")}
            req["done"]=clock_ms()
            m["wall"]=m["marks"].get("saved",{}).get("wall",(req["done"]-m["sent"])/1000)
            m["human"]=sum(w["human"] for w in m["waits"])
            m["tool"]=sum(w["returnTool"] for w in m["waits"])+sum(w["launchTool"] for w in m["calls"])
            m["estimatedCodex"]=sum(w["estimatedCodex"] for w in m["waits"])
            m["commandCount"]=sum(v["count"] for c in m["calls"] for v in c["requests"].values())
            m["localOther"]=m["wall"]-m["human"]-m["estimatedCodex"]-m["tool"]-m["engineBatch"]
            atomic(progress,m)
        print(json.dumps(dict(result=m["result"],digest=m["startingDigest"][:8],version=m["version"][:8],
              marks={k:round(v["wall"],3) for k,v in m["marks"].items()},time=round(m["wall"],3),
              engine=round(m["engineBatch"],3),waits=len(m["waits"]),estimated=round(m["estimatedCodex"],3),
              tool=round(m["tool"],3),error=req.get("error"),last=m["last"]),ensure_ascii=False))

def main():
    entry=clock_ms()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("op",choices=("extract","run"))
    ap.add_argument("mode")
    ap.add_argument("profile")
    ap.add_argument("--batch",required=True)
    ap.add_argument("--port",type=int,default=17643)
    ap.add_argument("--sent",type=int,default=0)
    ap.add_argument("--returned",type=int,default=0)
    ap.add_argument("--category",choices=("routine","boss","fault","risk","unknown"),default="routine")
    ap.add_argument("--human",type=int,default=0)
    ap.add_argument("--orders",type=json.loads,default=[])
    args=ap.parse_args()
    folder,_=locate(args.batch)
    if args.op=="extract":extract(folder,args.mode,args.profile)
    elif args.mode not in ("directed","local"):raise ValueError(args.mode)
    else:run(folder,args,entry)

if __name__=="__main__":main()
