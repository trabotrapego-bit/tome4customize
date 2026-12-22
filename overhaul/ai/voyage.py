"""Run a real, timed multi-zone expedition, carrying all stops through to the next call."""
import argparse
import heapq
import json
import math
import re
import time
from datetime import datetime
from checkpoints import atomic,exclusive,read,locate,now
from expedition import Expedition,enemies,marker,summarize,known_step,named_gates
from paired import meters,clock_ms,answer,summary,safe,treasure,fingerprint,OrderInterrupted
from ai import DEFAULT_PORT

CLOSED={"complete","victory","recovered","withdrawn","arrived"}

def recall(a):
    s=a.state
    if s["phase"]!="ready" or enemies(s) or s["player"].get("ground")=="unstable sand tunnel":return False
    direct=[v for v in a.m.points() if re.search(r"circle to the surface|(?:portal|exit) to (the )?world\s*map",v[0],re.I)]
    if len(direct)==1:return a.move_on(direct[0])
    if len(direct)>1:return False
    gear=a.m.observe(True)["player"]["gear"]
    rod=next((o for o in gear if re.match(r"Rod of Recall \([1-9]\d*/\d+\)",o["name"])),None)
    if not rod:return False
    a.act("use","transition",index=rod["index"],inven=rod["inven"],expect=rod["name"])
    if a.state["phase"]=="ready" and not enemies(a.state) and a.state["zone"]!="wilderness":
        a.run("wait","transition",limit=42,stopEnemy=True)
    return finish_return(a)

def finish_return(a):
    for i in range(8):
        if a.state["zone"]=="wilderness":return True
        if a.state["phase"]!="dialog":break
        d=a.state["dialog"]
        if d["kind"]=="mod.dialogs.ShowEquipInven" and "transmogrification" in d["title"].lower():
            a.chest()
            a.act("key","transition",key="EXIT")
        elif "transmogrification" in d.get("title","").lower() and a.choose("^close$","transition"):continue
        elif not a.decide_dialog():break
    return a.state["zone"]=="wilderness"

def evade(a,goal):
    """Take one legal, explored world-map step, staying out of reach of visible enemies."""
    s=a.state
    if s["zone"]!="wilderness" or s["phase"]!="ready":return False
    p=s["player"]
    rows=s["map"]["rows"]
    cur=(p["x"],p["y"])
    bad=[(e["x"],e["y"]) for e in enemies(s)]
    if not bad:return False
    avoid={(v["x"],v["y"]) for v in s["map"]["points"] if v["symbol"]=="!"}
    avoid.update((e["x"],e["y"]) for e in s.get("visible",[]))
    visited={(e["end"]["x"],e["end"]["y"]) for e in a.book["history"][-12:] if e["category"]=="travel"}
    closest=lambda x,y:min(max(abs(x-u),abs(y-v)) for u,v in bad)
    candidates=[]
    for d in (1,2,3,4,6,7,8,9):
        x,y=cur[0]+(d-1)%3-1,cur[1]+1-(d-1)//3
        if not (0<=y<len(rows) and 0<=x<len(rows[y])) or rows[y][x] in "# ~":continue
        if (x,y) in avoid or closest(x,y)<min(4,max(2,closest(*cur))):continue
        cost=math.dist((x,y),goal)+2.3*max(0,5-closest(x,y))+4*((x,y) in visited)
        candidates.append((cost,d))
    if not candidates:return False
    a.act("move","travel",dir=min(candidates)[1])
    return (a.state["player"]["x"],a.state["player"]["y"])!=cur

def patrol_step(s,goal,positions,recent,stage=False,scouting=False):
    """Seek a route around recently observed patrols, on known terrain only."""
    p,rows=s["player"],s["map"]["rows"]
    start=(p["x"],p["y"])
    blocked={(v["x"],v["y"]) for v in s["map"]["points"] if v["symbol"]=="!" or "sealed" in v.get("name","").lower()}
    blocked.update((v["x"],v["y"]) for v in s.get("visible",[]))
    def clearance(pos):
        return min(max(abs(pos[0]-x),abs(pos[1]-y)) for x,y in positions)
    minimum=min(4,max(2,clearance(start)))
    if scouting:
        # An old sighting near us must not lower the clearance from a live foe.
        live=[max(abs(start[0]-v["x"]),abs(start[1]-v["y"])) for v in enemies(s)]
        minimum=max(minimum,min(4,min(live,default=4)))
    best=None
    near=(math.dist(start,goal),0)
    cost={start:0}
    queue=[(0,start,0)]
    while queue:
        distance,(x,y),step=heapq.heappop(queue)
        if distance!=cost[x,y]:continue
        if not scouting and (x,y)==goal:return step or None
        if stage and step and clearance((x,y))>=4:
            near=min(near,(math.dist((x,y),goal)+.15*distance,step))
        # A revealed entrance can lie beyond an unexplored gap. Approach a
        # safe frontier, preferring paths that do not lead straight back.
        edge=False
        for d in (2,4,6,8,1,3,7,9):
            u,v=x+(d-1)%3-1,y+1-(d-1)//3
            if not (0<=v<len(rows) and 0<=u<len(rows[v])):continue
            if rows[v][u]==" ":
                edge=True
                continue
            if rows[v][u] in "#~" or (u,v) in blocked or cost.get((u,v),math.inf)<=distance+1:continue
            away=clearance((u,v))
            if away<minimum:continue
            value=distance+1+max(0,5-away)*.6+3*((u,v) in recent)
            if value>=cost.get((u,v),math.inf):continue
            cost[u,v]=value
            heapq.heappush(queue,(value,(u,v),step or d))
        if edge and step and (not scouting or (x,y) not in recent):
            option=(math.dist((x,y),goal)+.4*distance,step)
            if best is None or option<best:best=option
    # A temporary obstruction on a fully known road is not a missing
    # entrance. Avoid backtracking towards an unrelated unexplored edge.
    if stage and known_step(dict(s,visible=[]),goal):
        return near[1] or None
    return best[1] if best else None


def road_pause(s,positions):
    p=s["player"]
    if (s["zone"]!="wilderness" or s["phase"]!="ready" or s["reason"] not in
            ("ready","arrived-or-interrupted","action","saved") or s.get("unsafe")
            or p["hp"]<p["maxhp"]*.92 or p["load"]>p["maxLoad"]
            or any(e.get("status")=="detrimental" for e in p["effects"].values())
            or p["resources"].get("air",{}).get("suffocating")):return False
    return bool(positions) and all(max(abs(x-p["x"]),abs(y-p["y"]))>=4 for x,y in positions)


def cross(a,r,point):
    name,x,y=point
    if not a.navigate(x,y) or point not in a.m.points():return False
    r["pendingGate"]=dict(origin=marker(a.state),goal=r["remaining"][0],point=[name,x,y],
                          index=len(a.book["history"]))
    return a.take_stairs()


def go_world(a,r,cap=75,detour=True,stage=False,scout_detour=None,remember_patrol=True):
    name,direction=r["remaining"][0],r["direction"]
    before=a.state["zone"]
    if before!="wilderness":return False
    seen=set()
    patrol={}
    sightings={}
    trail=[]
    pauses=0
    # None keeps the normal route until it would stop for a repeated scout state.
    rescue=scout_detour is None
    for _ in range(cap):
        s=a.state
        if s["phase"]=="dialog":
            if not a.decide_dialog():break
            continue
        if s["phase"]!="ready" or s["reason"] in ("paused","manual") or a.book.get("halt"):break
        if s["zone"]!=before:return False
        p=s["player"]
        matches=[pt for pt in a.m.points() if name.casefold() in pt[0].casefold()]
        if len(matches)>1:
            matches=[pt for pt in matches if name.casefold()==pt[0].casefold()]
            if len(matches)!=1:break
        foes=enemies(s)
        if foes and all(e.get("patrol") for e in foes) and matches:
            # Stay on the known route. A world encounter can only be resolved
            # by actual contact in the engine, never by spotting an actor.
            key=(p["x"],p["y"],tuple((v["x"],v["y"],v["name"]) for v in foes))
            if key in seen:break
            seen.add(key)
            goal=matches[0][1:]
            if (p["x"],p["y"])==goal:
                r["pendingGate"]=dict(origin=marker(s),goal=name,point=list(matches[0]),index=len(a.book["history"]))
                return a.take_stairs()
            route=dict(s,visible=[v for v in s["visible"] if not (v.get("hostile") and v.get("patrol"))])
            step=known_step(route,goal)
            if step is None:break
            a.act("move","travel",dir=step)
            if a.state["player"]["hp"]<p["hp"]:break
            continue
        patrol={k:t for k,t in patrol.items() if s["actions"]-t<12}
        if remember_patrol and rescue and detour and not matches:
            sightings={k:t for k,t in sightings.items() if s["actions"]-t<12}
            for e in foes:
                if e.get("patrol"):sightings[e["x"],e["y"]]=s["actions"]
        if detour and (matches or scout_detour):
            for e in enemies(s):patrol[e["x"],e["y"]]=s["actions"]
        key=(p["x"],p["y"],s["map"]["known"],tuple((v["x"],v["y"]) for v in enemies(s)),tuple(sorted(patrol)),pauses)
        if key in seen:
            if not (rescue and detour and not matches and (foes or sightings)):break
            rescue=False
            scout_detour=True
            if not foes:
                # Evading a visible patrol can put us back on the exact
                # frontier that first triggered it. Replan once from memory.
                patrol.update(sightings)
                r.setdefault("lostPatrol",[]).append(s["actions"])
            trail.extend((v["end"]["x"],v["end"]["y"]) for v in a.book["history"][-12:]
                         if v["category"]=="travel" and v["area"]==marker(s))
            for e in foes:patrol[e["x"],e["y"]]=s["actions"]
            r.setdefault("scoutDetours",[]).append(dict(action=s["actions"],x=p["x"],y=p["y"],goal=name))
        seen.add(key)
        if patrol and not matches and scout_detour:
            # An unseen entrance has no target coordinate. Select a reachable
            # exploration edge and move just one step before observing again.
            origin=p["x"],p["y"]
            heading=(origin[0]+direction[0]*18,origin[1]+direction[1]*18)
            step=patrol_step(s,heading,patrol,set(trail[-12:]),scouting=True)
            if step:
                trail.append(origin)
                a.act("move","travel",dir=step)
                if a.state["player"]["hp"]<p["hp"]:break
                continue
            if not foes:break
        if patrol and matches and (p["x"],p["y"])!=matches[0][1:]:
            recent=set(trail[-10:])
            step=patrol_step(s,matches[0][1:],patrol,recent,stage)
            if step:
                trail.append((p["x"],p["y"]))
                a.act("move","travel",dir=step)
                if a.state["player"]["hp"]<p["hp"]:break
                continue
            if stage and pauses<16 and road_pause(s,patrol):
                a.act("wait","travel")
                t=a.state
                if (t["phase"]!="ready" or t["zone"]!=before or t["reason"]!="action"
                        or t["actions"]<=s["actions"] or t["player"]["hp"]<p["hp"]):break
                pauses+=1
                continue
            if not enemies(s):break
        if enemies(s):
            goal=matches[0][1:] if matches else (p["x"]+direction[0]*10,p["y"]+direction[1]*10)
            if not evade(a,goal):break
        elif not matches:
            a.scout(6,direction)
        else:
            if cross(a,r,matches[0]):return True
            # Walking can stop at a visible patrol before the entrance.
            # Replan from the new position; never repeat submitted stairs.
            if r.get("pendingGate") or a.state["zone"]!=before:break
    return False

def entered(a,r):
    r.pop("pendingGate",None)
    goal=r["remaining"].pop(0)
    r["destinations"].append(dict(goal=goal,at=now().isoformat(),area=marker(a.state)))
    orders=r.get("arrive",{}).pop(marker(a.state),[])
    if orders:
        if a.state["phase"]!="ready" or enemies(a.state):raise RuntimeError("Arrival interrupted, check orders")
        answer(a,orders)

def town_exit(a,goal):
    """Use a named exit in a known town without sweeping or looting the town."""
    points=[(p["name"],p["x"],p["y"]) for p in a.state["map"]["points"]
            if p.get("crossZone") and p["symbol"] in (">","<")]
    direct=[pt for pt in points if goal.casefold() in pt[0].casefold()]
    if len(direct)>1:direct=[pt for pt in direct if goal.casefold()==pt[0].casefold()]
    surface=[pt for pt in points if re.search(r"world\s*map",pt[0],re.I)]
    if len(direct)==1:return direct[0],True
    if not direct and len(surface)==1:return surface[0],False
    return None,False

def cruise(a,r):
    notices=0
    for _ in range(45):
        s=a.state
        if a.book.get("halt"):return "time-limit"
        if s["zone"]=="eidolon-plane":return "death"
        if s.get("winner"):return "victory"
        if s.get("overload"):return s["reason"]
        if s["reason"] in ("paused","manual","withdrawn","withdraw-interrupted"):return s["reason"]
        if s["zone"]=="wilderness" and s["phase"]=="dialog":
            d=s.get("dialog") or {}
            if (notices<3 and not d.get("choices") and not d.get("buttons")
                    and d.get("kind") in ("mod.dialogs.QuestPopup","mod.dialogs.LorePopup")):
                notices+=1
                a.act("key","transition",key="EXIT")
                continue
            return "choice"
        gate=r.get("pendingGate")
        if gate:
            origin=gate["origin"]
            steps=a.book["history"][gate["index"]:]
            if (not steps or steps[0]["op"]!="stairs" or steps[0].get("error")
                    or not r["remaining"] or gate["goal"]!=r["remaining"][0]):return "exit-choice"
            if marker(s)==origin and s["phase"]=="dialog":
                if not a.finish_stairs(origin):return "exit-choice"
            if marker(a.state)!=origin:
                crossings=[v for v in a.book["history"][gate["index"]:] if v["area"]!=v["end"]["area"]]
                if (len(crossings)!=1 or crossings[0]["area"]!=origin or
                        crossings[0]["end"]["area"]!=marker(a.state)):return "exit-choice"
                entered(a,r)
                continue
            return "exit-choice"
        if s["zone"]=="wilderness":
            if r.get("returning"):r.pop("returning")
            if not r["remaining"]:
                if a.save() and a.state["reason"]=="saved":
                    return "withdrawn" if r.get("departed") and not r["destinations"] else "complete"
                return "save-unconfirmed"
            if not go_world(a,r):
                if (a.state.get("dialog") or {}).get("patrol"):return "patrol-choice"
                if a.state.get("zone")=="ambush":
                    if not a.state.get("patrolBattle"):return "world-choice"
                    r["patrolBattle"]=True
                    continue
                return "world-choice"
            entered(a,r)
            continue
        if r.get("leave") and not r.get("departed"):
            p=s["player"]
            air=p["resources"].get("air",{})
            if (s["phase"]!="ready" or enemies(s) or p["hp"]<p["maxhp"]*.92 or
                    air.get("suffocating") or (air.get("terrain",0)<0 and not (air.get("water") or air.get("noBreath")))):
                return "recall-unsafe"
            a.defer(r["leave"])
            r["departed"]=marker(s)
            r["returning"]=True
            if not recall(a):return "recall-interrupted"
            continue
        if r.get("arrivalOnly") and r["destinations"] and not r["remaining"]:
            if s["phase"]=="dialog" and a.decide_dialog():continue
            if s["phase"]!="ready" or enemies(s):return "arrival-interrupted"
            return "arrived" if a.save() and a.state["reason"]=="saved" else "save-unconfirmed"
        if s["zone"].startswith("town-"):
            if s["phase"]=="dialog" and a.decide_dialog():continue
            if s["phase"]!="ready" or enemies(s) or not r["remaining"]:return "town-choice"
            pt,direct=town_exit(a,r["remaining"][0])
            if not pt or not a.move_on(pt):return "town-exit"
            if direct:entered(a,r)
            elif a.state["zone"]!="wilderness":return "town-exit"
            continue
        if r.get("returning"):
            if not finish_return(a):return "recall-interrupted"
            continue
        last=a.book["history"][-1] if a.book["history"] else {}
        saved=(last.get("op")=="save" and last.get("session")==a.session and
               last.get("end",{}).get("rev")==s["rev"] and s["reason"]=="saved" and
               a.book["floors"].get(marker(s),{}).get("done") and not a.exits() and not treasure(s))
        if not saved:a.follow(96,checkpoint=True,waypoint=r["remaining"][0] if r["remaining"] else None)
        s=a.state
        f=a.book["floors"].get(marker(s),{})
        if a.book.get("halt"):return "time-limit"
        if s.get("winner"):return "victory"
        if s["zone"]=="wilderness":continue
        if s["zone"]=="eidolon-plane":return "death"
        if s["reason"] in ("withdrawn","withdraw-interrupted"):return s["reason"]
        if s["phase"]!="ready":return "choice" if s["phase"]=="dialog" else s["phase"]
        if enemies(s) or not f.get("done") or treasure(s) or s["reason"]!="saved":return s["reason"]
        direct=named_gates(s,r["remaining"][0]) if r["remaining"] else []
        if len(direct)>1:return "exit-choice"
        exits=a.exits()
        if r.get("patrolBattle") and s["zone"]=="ambush":
            surface=[v for v in a.m.points() if re.search(r"world\s*map|wilderness|exit to|way back",v[0],re.I)]
            if len(surface)!=1 or not a.move_on(surface[0]) or a.state["zone"]!="wilderness":return "exit-interrupted"
            r.pop("patrolBattle",None)
            continue
        if exits and not direct:return "exit-interrupted"
        if exits:
            for point in exits:a.defer("转入计划支线，后续楼层待回访",point=point)
        r["finished"].append(dict(at=now().isoformat(),area=marker(s),level=s["player"]["level"]))
        if not r["remaining"] and not r["endWorld"]:return "complete"
        if direct:
            if not cross(a,r,direct[0]):return "exit-interrupted"
            entered(a,r)
            continue
        r["returning"]=True
        if not recall(a):return "recall-interrupted"
    return "route-limit"

def segment_stats(a,r):
    visits=[]
    t=r["sent"]
    for n,h in enumerate(a.book["history"][r["startIndex"]:]):
        at=datetime.fromisoformat(h["at"]).timestamp()*1000
        if not visits or visits[-1]["area"]!=h["area"]:
            visit=dict(area=h["area"],entered=t,active=0,actions=0,commands=0)
            visits.append(visit)
        v=visits[-1]
        v["commands"]+=1
        v["actions"]+=h["actions"]
        v["active"]=round(v["active"]+h["seconds"],6)
        if h.get("cleared") and not h.get("invalidated"):
            v.setdefault("first",round((at-v["entered"])/1000,4))
            v["last"]=round((at-v["entered"])/1000,4)
            v["known"]=h["end"].get("known") or a.book["floors"].get(v["area"],{}).get("known")
        if h["op"]=="save" and h["end"]["reason"]=="saved":
            v["saved"]=round((at-v["entered"])/1000,4)
        if h["area"]!=h["end"]["area"]:
            v["through"]=round((at-v["entered"])/1000,4)
            t=at
        v["end"]=at
    for v in visits:
        related=[w for w in r["waits"] if v["entered"]<=w["returned"]<v["end"]]
        v.update(interventions=len(related),estimatedCodex=round(sum(w["estimate"] for w in related),4))
    return visits

def start_or_resume(folder,args,entry):
    root=folder/"campaign"
    out=root/"voyages"
    out.mkdir(parents=True,exist_ok=True)
    log=out/(safe(args.id)+".json")
    with exclusive(folder/"expedition.lock"):
        raw=read(log,{})
        stats={}
        with meters(stats):
            a=Expedition(folder,args.port)
            if hasattr(args,"expected_rev"):
                if args.expected_rev!=a.state["rev"]:
                    raise RuntimeError("开始前战局已变化")
                # A fresh, explicitly requested route can start from a pause.
                if a.state["reason"] in ("manual","paused"):a.state["reason"]="ready"
                if not a.file.exists():a.write()
            sent=args.sent or entry
            if entry<sent-10 or entry-sent>30000:raise ValueError("Invalid send time")
            if not raw:
                if args.arrival_only and not args.to:raise ValueError("Choose at least one destination")
                r=dict(id=args.id,session=a.session,name=a.book["name"],subclass=a.hero,start=summarize(a.state),
                 leave=args.leave,arrivalOnly=args.arrival_only,
                 startIndex=len(a.book["history"]),sent=sent,baseActive=a.state["activeMs"],remaining=args.to,
                 direction=args.direction or [0,0],endWorld=args.end_world,arrive=dict(args.arrive),destinations=[],finished=[],waits=[],calls=[])
            else:
                r=raw
                if r.get("result") in CLOSED or r["session"]!=a.session:raise ValueError("Closed or changed session")
                if a.state["actions"]!=r["last"]["actions"]:raise ValueError("Control changed outside this voyage")
                done=r["calls"][-1]["done"]
                received=args.returned or done
                other=args.human+args.inspect_ms
                if not done<=received<=sent or min(args.human,args.inspect_ms)<0 or other>sent-received:
                    raise ValueError("Invalid tool timing")
                r["waits"].append(dict(returned=received,sent=sent,tool=(received-done+args.inspect_ms)/1000,
                    inspection=args.inspect_ms/1000,category=args.category,
                    human=args.human/1000,estimate=(sent-received-other)/1000 if args.returned else 0,
                    unassigned=0 if args.returned else (sent-done-other)/1000,reason=r["result"],orders=args.orders))
            op=dict(sent=sent,launch=(entry-sent)/1000,requests=stats,build=fingerprint())
            if args.direction is not None:
                op["direction"]=r["direction"]=args.direction
            if not r["calls"]:op["arrivalOrders"]=args.arrive
            r["calls"].append(op)
            try:
                answer(a,args.orders)
                if args.withdraw:
                    if not a.save():raise RuntimeError("No safe withdrawal point")
                    a.defer(args.withdraw)
                    result="withdrawn"
                else:result="hold" if args.hold else cruise(a,r)
            except OrderInterrupted as exc:
                result=exc.reason
                op["pending"]=exc.pending
            except (RuntimeError,OSError,ValueError,KeyError) as e:
                result="fault"
                op["error"]=str(e)
                a.m.state=a.m.observe()
            if getattr(args,"interrupt",None) and args.interrupt.is_set() and result!="time-limit":
                result="manual" if a.state["reason"]=="manual" else "paused"
                op.pop("error",None)
            final_state=summary(a)
            end=clock_ms()
            r["deaths"]=sum(1 for h in a.book["history"][r["startIndex"]:] if
                h["end"]["area"].startswith("eidolon-plane:") and not h["area"].startswith("eidolon-plane:"))
            if result=="complete" and r["deaths"]:result="recovered"
            r.update(result=result,last=final_state,endIndex=len(a.book["history"]),updated=now().isoformat(),
                gameBatch=round((a.state["activeMs"]-r["baseActive"])/1000,6),wall=round((end-r["sent"])/1000,6),
                tool=round(sum(c["launch"] for c in r["calls"])+sum(w["tool"] for w in r["waits"]),6),
                human=sum(w["human"] for w in r["waits"]),unassigned=sum(w["unassigned"] for w in r["waits"]),
                estimatedCodex=round(sum(w["estimate"] for w in r["waits"]),6))
            r["waitShare"]=round(r["estimatedCodex"]/max(.001,r["wall"]),6)
            r["localOther"]=round(r["wall"]-r["gameBatch"]-r["tool"]-r["human"]-r["estimatedCodex"]-r["unassigned"],6)
            r["segments"]=segment_stats(a,r)
            op.update(done=clock_ms(),status=result,action=a.state["actions"])
            atomic(log,r)
        if hasattr(args,"expected_rev"):return r
        print(json.dumps(dict(result=result,wall=r["wall"],batch=r["gameBatch"],tool=r["tool"],n=len(r["waits"]),
            pending=op.get("pending"),
            estimate=r["estimatedCodex"],ratio=r["waitShare"],deaths=r["deaths"],fault=op.get("error"),last=r["last"],
            areas=[(v["area"],v.get("first"),v.get("saved")) for v in r["segments"]]),ensure_ascii=False))
        return r

def main():
    entry=clock_ms()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("id")
    ap.add_argument("--port",type=int,default=DEFAULT_PORT)
    ap.add_argument("--character",help="Keep an independent progress ledger for this profile")
    ap.add_argument("--to",action="append",default=[],help="Public entrance name or substring, in visit order")
    ap.add_argument("--direction",type=int,nargs=2,help="Scout direction, also accepted when resuming a route")
    ap.add_argument("--end-world",action="store_true")
    ap.add_argument("--leave",help="Record an unfinished area and recall before travelling to the next goal")
    ap.add_argument("--arrival-only",action="store_true",help="End at the last destination without treating arrival as clearance")
    ap.add_argument("--hold",action="store_true",help="Run only the submitted exception orders and wait for review")
    ap.add_argument("--withdraw",help="Record an unresolved route and close the timer after a confirmed safe save")
    ap.add_argument("--sent",type=int,default=0)
    ap.add_argument("--returned",type=int,default=0)
    ap.add_argument("--human",type=int,default=0)
    ap.add_argument("--inspect-ms",type=int,default=0,help="Measured tool time between successive calls, in milliseconds")
    ap.add_argument("--category",choices=("routine","boss","fault","risk","unknown"),default="routine")
    ap.add_argument("--orders",type=json.loads,default=[])
    ap.add_argument("--arrive",type=json.loads,default={},help="One-shot orders by exact area, only at safe planned arrivals")
    args=ap.parse_args()
    folder,_=locate(args.batch)
    if args.character:
        folder=folder/"characters"/safe(args.character)
        folder.mkdir(parents=True,exist_ok=True)
    start_or_resume(folder,args,entry)
if __name__=="__main__":main()
