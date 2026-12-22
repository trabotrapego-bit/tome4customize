"""Persistent, public-state expedition. One character, no analysis DB access."""
import argparse
from collections import deque
from datetime import datetime
from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import threading
import supplies
import time

from ai import call,DEFAULT_PORT
from battle import preset,verify_plans,PLANS,patrol_policy
from checkpoints import atomic,exclusive,locate,now,read
from mission import Mission


def party_reserves(p,cfg,room,protected=None):
    """Last resort for an overloaded pack. Nothing here authorizes recycling."""
    rule=cfg.get("partyReserve")
    if not rule or p["load"]<=p["maxLoad"]:return []
    selected=[]
    for o in p["gear"]:
        if (not (o.get("share") or o.get("reserveShare")) or not o.get("known") or o.get("worn")
            or not o.get("counted") or o.get("chest") or o.get("special")
            or o.get("quality")!="normal" or not 0<math.ceil(o.get("weight",0))<=room
            or o["name"]==protected or breathing_item(o) or o.get("bonuses",{}).get("movement_speed")
            or o.get("bonuses",{}).get("max_encumber",0)>0):continue
        sub=o.get("subtype")
        if sub in cfg.get("share",[]) and sub not in cfg.get("preserve",[]):
            selected.append(o)
        elif (sub in rule.get("backupWeapons",[]) and o.get("type")=="weapon" and o.get("tier")==1
              and o.get("slot")=="MAINHAND" and any(k.get("worn") and k.get("known")
              and k.get("slot")=="MAINHAND" and k.get("subtype")==sub and (k.get("tier") or 0)>=1
              for k in p["gear"])):
            selected.append(o)
    return selected


def stash_candidates(p,cfg,protected=None):
    """Only proven redundant basic gear, or explicit class exclusions."""
    rule=cfg.get("stash",{})
    if not rule:return []
    equipped=[o for o in p["gear"] if o.get("worn") and o.get("known")]
    occupied={o.get("subtype") for o in equipped}
    def inferior(o):
        if not rule.get("spareArmor") or o.get("slot") not in ("BODY","FEET","HANDS","HEAD","CLOAK"):return False
        for old in equipped:
            if (old.get("slot"),old.get("subtype"))!=(o["slot"],o["subtype"]):continue
            better=True
            for group in ("combat","bonuses","stats","resists","damage","breath"):
                a,b=old.get(group,{}),o.get(group,{})
                for key in a.keys()|b.keys():
                    before,after=a.get(key,0),b.get(key,0)
                    if not all(type(v) in (int,float) for v in (before,after)):return False
                    if (before>after if key in ("fatigue","physspeed") else before<after):better=False
            if better:return True
        return False
    candidates=[]
    for o in p["gear"]:
        basic=o.get("type")=="weapon" and o.get("subtype") in rule.get("unusedBasicWeapons",[])
        if (not o.get("store") or o.get("worn") or not o.get("known") or o.get("quality")!="normal" or
            o.get("chest") or o.get("affixes") or (o.get("special") and not basic) or o.get("weight",0)<=0 or
            o.get("name")==protected or not o.get("tier") or o["tier"]>rule.get("tier",1) or
            o.get("subtype") in cfg.get("preserve",[]) or breathing_item(o) or
            o.get("bonuses",{}).get("movement_speed")):continue
        if (o.get("subtype") in rule.get("unused",[]) and o.get("subtype") not in occupied) or inferior(o):
            candidates.append(o)
    return sorted(candidates,key=lambda o:(-o["weight"],o["index"]))


def marker(state):
    return f"{state.get('zone')}:{state.get('depth')}"


def summarize(s):
    p=s.get("player",{})
    return dict(area=marker(s),x=p.get("x"),y=p.get("y"),level=p.get("level"),hp=p.get("hp"),
                maxhp=p.get("maxhp"),actions=s.get("actions"),turn=s.get("turn"),rev=s.get("rev"),
                phase=s["phase"],reason=s["reason"],winner=s.get("winner"),known=(s.get("map") or {}).get("known"))


def enemies(s):
    return [v for v in s.get("visible",[]) if v.get("hostile")]


ANSWER_KEYS={"speaker","choices","answer","prompt","area","minLife","minSummons","onStairs"}


def checked_answers(rules):
    if not isinstance(rules,list):raise ValueError("dialogs.answers must be a list")
    for rule in rules:
        if (not isinstance(rule,dict) or set(rule)-ANSWER_KEYS
                or not all(isinstance(rule.get(k),str) and rule[k].strip() for k in ("speaker","prompt","answer"))
                or not isinstance(rule.get("choices"),list) or not all(isinstance(t,str) and t.strip() for t in rule["choices"])
                or len(set(rule["choices"]))!=len(rule["choices"]) or rule["answer"] not in rule["choices"]
                or ("area" in rule and (not isinstance(rule["area"],str) or not rule["area"].strip()))
                or type(rule.get("onStairs",False))!=bool
                or rule.get("onStairs") and (len(rule["choices"])!=1 or not rule.get("area"))
                or type(rule.get("minLife",1)) not in (int,float) or not .92<=rule.get("minLife",1)<=1
                or type(rule.get("minSummons",0))!=int or rule.get("minSummons",0)<0):
            raise ValueError("Invalid dialogs.answers entry")
    return rules


def planned_choice(s,rules,on_stairs=False):
    """Match a preselected conversation by its complete visible menu, never by index alone."""
    d=s.get("dialog") or {}
    if not (s.get("phase")=="dialog" and d.get("kind")=="mod.dialogs.Chat" and d.get("speaker")
            and not d.get("buttons") and d.get("choices") and not enemies(s)):return
    p=s["player"]
    if (p["hp"]<.92*p["maxhp"] or p.get("load",0)>p.get("maxLoad",0)
            or p.get("resources",{}).get("air",{}).get("suffocating")
            or on_stairs and (p["hp"]<p["maxhp"] or len(d["choices"])!=1)
            or any(v.get("status")=="detrimental" and not (on_stairs and p.get("zoneEffects",{}).get(k))
                   for k,v in p["effects"].items())):return
    labels=[re.sub(r"^[a-zA-Z]\)\s*","",v["text"]).strip() for v in d["choices"]]
    if len(set(labels))!=len(labels):return
    hits=[]
    for rule in rules:
        if (rule.get("onStairs",False)!=on_stairs or rule.get("speaker")!=d["speaker"] or rule.get("choices")!=labels
                or rule.get("answer") not in labels or not rule.get("prompt")
                or rule["prompt"] not in d.get("text","") or rule.get("area",marker(s))!=marker(s)):continue
        if set(rule)-ANSWER_KEYS:return
        if p["hp"]<rule.get("minLife",.92)*p["maxhp"]:return
        if sum(1 for v in s.get("visible",[]) if v.get("summoned") and not v.get("hostile"))<rule.get("minSummons",0):return
        hits.append(d["choices"][labels.index(rule["answer"])]["index"])
    return hits[0] if len(hits)==1 else None


def dodge_contact(before,after,battle):
    """A single ordinary foe revealed by one safe step can use the regular combat plan."""
    if (not battle.get("plan") or battle.get("stopEnemy") or before["reason"]!="unseen-hit"
        or before["phase"]!="ready" or after["phase"]!="ready" or after["reason"]!="action"
        or enemies(before) or marker(before)!=marker(after) or after["actions"]!=before["actions"]+1):
        return False
    foes=enemies(after)
    if len(foes)!=1 or not 0<(foes[0].get("rank") or 0)<=2:return False
    p,q=before["player"],after["player"]
    if (max(abs(p["x"]-q["x"]),abs(p["y"]-q["y"]))!=1 or q["hp"]<p["hp"]
        or q["maxhp"]!=p["maxhp"] or q["hp"]<q["maxhp"]*max(.8,battle.get("danger",.45))
        or q.get("ground")=="unstable sand tunnel" or q.get("resources",{}).get("air",{}).get("suffocating")):
        return False
    for k,e in q["effects"].items():
        if e.get("status")!="detrimental":continue
        if k not in ("EFF_SLOW","EFF_INFUSION_COOLDOWN","EFF_RUNE_COOLDOWN"):return False
        if k not in p["effects"] or e.get("turns",999)>p["effects"][k].get("turns",0):return False
    return True


def retreat_threats(s,battle):
    """Ordinary ranged pressure only. Both instant actions must leave these gates intact."""
    p=s["player"]
    if (s["phase"]!="ready" or s.get("overload") or not battle.get("plan") or battle.get("stopEnemy")
        or p["hp"]<p["maxhp"]*max(.60,battle.get("danger",.45))
        or p.get("ground")=="unstable sand tunnel" or p.get("resources",{}).get("air",{}).get("suffocating")
        or any(e.get("status")=="detrimental" and k not in ("EFF_INFUSION_COOLDOWN","EFF_RUNE_COOLDOWN","EFF_EXHAUSTION")
               for k,e in p["effects"].items())):return None
    foes={}
    for v in enemies(s):
        if not 0<(v.get("rank") or 0)<=3:return None
        pos=v["x"],v["y"]
        foes[pos]=max(abs(pos[0]-p["x"]),abs(pos[1]-p["y"]))
        if foes[pos]<4:return None
    return foes


def descent(point):
    """A named inter-zone staircase needs a new route decision."""
    if point["symbol"]!=">" or point.get("crossZone"):return False
    name=point["name"].casefold()
    if re.search(r"world\s*map|previous|exit to|back to|surface|return",name):return False
    return "crossZone" in point or bool(re.search(r"next (level|floor)|\bdown\b|deeper",name))


def named_gates(state,goal):
    """Only a named, visible inter-zone stair can override ordinary descent."""
    if not isinstance(goal,str) or not goal.strip():return []
    key=goal.strip().casefold()
    found=[(pt["name"],pt["x"],pt["y"]) for pt in state.get("map",{}).get("points",[])
           if pt.get("crossZone") and pt.get("symbol") in (">","<") and key in pt["name"].casefold()]
    return [v for v in found if v[0].casefold()==key] or found


def breathing_item(o):
    return o.get("known") and (o.get("breath",{}).get("water",0)>0 or o.get("bonuses",{}).get("no_breath",0)>0)


def hint_step(s,dx,dy):
    """Use the public direction hint. At a wall prefer a known open diagonal."""
    p=s["player"]
    terrain=s["map"]
    rows=terrain["rows"]
    blocked={(v["x"],v["y"]) for v in terrain["points"] if v["symbol"]=="!"}
    blocked.update((a["x"],a["y"]) for a in s.get("visible",[]))
    def free(x,y):
        return (0<=y<len(rows) and 0<=x<len(rows[y]) and rows[y][x]=="." and (x,y) not in blocked)
    x,y=p["x"],p["y"]
    if free(x+dx,y+dy):return 5+dx-3*dy
    if (x+dx,y+dy) in blocked:return None
    candidates=[]
    for d in (1,2,3,4,6,7,8,9):
        u,v=(d-1)%3-1,1-(d-1)//3
        if u*dx+v*dy<=0 or not free(x+u,y+v):continue
        # Demand a second known step in the indicated direction. Never
        # enter fog, a marked trap or an occupied tile to resolve a loop.
        if not free(x+u+dx,y+v+dy):continue
        candidates.append((sum(free(x+u+i*dx,y+v+i*dy) for i in (2,3,4)),d))
    return max(candidates)[1] if candidates else None


def retreat_path(s,limit=18):
    """Find the nearest reachable previous floor with no known hazards on the path."""
    p=s["player"]
    m=s["map"]
    exits={(o["x"],o["y"]) for o in m["points"] if o["symbol"]=="<" and not o.get("crossZone")
           and re.search("previous|up|back",o["name"],re.I)}
    if not exits:return None
    start=(p["x"],p["y"])
    deny={(v["x"],v["y"]) for v in s.get("visible",[])}
    deny.update((v["x"],v["y"]) for v in m["points"] if v["symbol"]=="!" or "sealed" in v["name"].lower())
    air=p.get("resources",{}).get("air",{})
    passable=".+$"+("~" if air.get("water") else "")
    q=deque([(start,[])])
    rows=m["rows"]
    seen={start}
    foes=enemies(s)
    while q:
        pos,path=q.popleft()
        if pos in exits:return path
        if len(path)>=limit:continue
        steps=[]
        for d in (8,2,4,6,1,3,7,9):
            x,y=pos[0]+(d-1)%3-1,pos[1]+1-(d-1)//3
            at=x,y
            if at in seen or at in deny or not (0<=y<len(rows) and 0<=x<len(rows[y])):continue
            if at not in exits and rows[y][x] not in passable:continue
            dist=min((max(abs(x-e["x"]),abs(y-e["y"])) for e in foes),default=99)
            if dist<=1 and at not in exits:continue
            steps.append((-dist,at,d))
        for _,at,d in sorted(steps):
            seen.add(at)
            q.append((at,path+[(d,*at)]))
    return None


def air_path(s):
    """Nearest known breathing tile. Never rely on unseen air bubbles."""
    p=s["player"]
    air=p.get("resources",{}).get("air",{})
    if s["phase"]!="ready" or enemies(s) or air.get("water") or air.get("noBreath"):return []
    if p["hp"]<.92*p["maxhp"] or air.get("current",0)<.75*air.get("max",100):return []
    rows=s["map"]["rows"]
    blocked={(pt["x"],pt["y"]) for pt in s["map"]["points"] if pt["symbol"]=="!"}
    blocked.update((v["x"],v["y"]) for v in s.get("visible",[]))
    start=p["x"],p["y"]
    loss=max(1,-air.get("terrain",-5)-air.get("regen",0))
    budget=min(8,int((air["current"]-.75*air["max"])/loss)+1)
    if rows[start[1]][start[0]]!="~":return []
    queue=deque([(start,[])])
    seen={start}
    while queue:
        (x,y),path=queue.popleft()
        if len(path)>=budget:continue
        for d in (2,4,6,8,1,3,7,9):
            u,v=x+(d-1)%3-1,y+1-(d-1)//3
            if (u,v) in seen or (u,v) in blocked or not (0<=v<len(rows) and 0<=u<len(rows[v])):continue
            seen.add((u,v))
            if rows[v][u]==".":return path+[d]
            if rows[v][u]=="~":queue.append(((u,v),path+[d]))
    return []


def timings(book):
    """Split real elapsed time at visible area changes. Never infer model latency."""
    visits=[]
    current=None
    prev={}
    for h in book["history"]:
        at=datetime.fromisoformat(h["at"])
        if current is None or current["area"]!=h["area"]:
            current=dict(area=h["area"],entered=None,active=0,actions=0,external=None,passes=0)
            visits.append(current)
        if h["category"]=="floor":
            current["active"]=round(current["active"]+h["seconds"],6)
            current["actions"]+=h["actions"]
            if h.get("cleared") and not h.get("invalidated"):
                if current["entered"]:
                    wall=round((at-datetime.fromisoformat(current["entered"])).total_seconds(),3)
                    current.setdefault("first",wall)
                    current["last"]=wall
                current["passes"]+=1
                current["localAtClear"]=current["active"]
                current["external"]=current.get("gaps")
        end=h["end"]["area"]
        if end!=h["area"]:
            if current["entered"]:
                current["through"]=round((at-datetime.fromisoformat(current["entered"])).total_seconds(),3)
            current=dict(area=end,entered=h["at"],active=0,actions=0,external=None,passes=0,
                         coarse="." not in h["at"],gaps=0 if h.get("driver") else None)
            visits.append(current)
        elif h.get("driver") and prev.get("driver") and prev["driver"]!=h["driver"] and current.get("gaps") is not None:
            gap=(at-datetime.fromisoformat(prev["at"])).total_seconds()-h["seconds"]
            current["gaps"]=round(current["gaps"]+max(0,gap),3)
            if h.get("cleared") and not h.get("invalidated"):current["external"]=current["gaps"]
        prev=h
    return [v for v in visits if v["passes"] or v["active"]>0 and v["area"] in book["floors"]]


class Expedition:
    def __init__(self,folder,port=DEFAULT_PORT):
        self.path=folder/"campaign"
        self.path.mkdir(exist_ok=True)
        self.m=Mission(port)
        self.port=port
        self.driver=now().isoformat(timespec="microseconds")
        tactics=call("tactics",port,op="get")
        self.session=tactics["session"]
        p=self.m.state["player"]
        self.hero=p["descriptor"]["subclass"]
        self.file=self.path/"journey.json"
        self.book=read(self.file,dict(hero=self.hero,name=p["name"],started=now().isoformat(),
                       floors={},visits=[],deferred=[],history=[],quests=[]))
        if self.book["hero"]!=self.hero or self.book["name"]!=p["name"]:
            raise ValueError("Expedition belongs to another character")
        self.policy=preset(self.hero)
        if tactics.get("plans") and tactics["plans"]!=tactics.get("defaults"):
            battle=self.policy.setdefault("battle",{})
            for k in PLANS:battle.pop(k,None)
            battle.update(tactics["plans"])
        self.m.policy=self.policy
        self.last=None
        self.configure()

    @property
    def state(self):return self.m.state

    def configure(self):
        plan=read(self.path/"orders.json",{})
        if plan:
            if plan.get("subclass")!=self.hero:raise ValueError("Wrong class")
            self.policy.setdefault("battle",{}).update(plan.get("battle",{}))
            if "travel" in plan:
                if not isinstance(plan["travel"],dict):raise ValueError("Travel options must be an object")
                self.policy.setdefault("travel",{}).update(plan["travel"])
            for opt in ("supplies","sustains","dialogs"):
                if opt in plan:self.policy[opt]=plan[opt]
        battle=self.policy.setdefault("battle",{})
        checked_answers(self.policy.get("dialogs",{}).get("answers",[]))
        patrol_policy(self.policy.get("travel",{}).get("patrol","skip"))
        battle.setdefault("deferVaults",True)
        battle.setdefault("pickup",True)
        battle.setdefault("passages",self.policy.get("travel",{}).get("passages",{
            "wall":"sandwall","tunnel":"unstable sand tunnel","wait":60,"limit":320,
            "guides":{"sandworm burrower":True,"huge sandworm burrower":True}}))
        battle["profile"]=True
        self.refresh_tools()
        plans={k:battle[k] for k in PLANS if k in battle}
        if plans:verify_plans(plans,self.hero)

    def refresh_tools(self):
        specs=self.policy.get("supplies",{}).get("tools",[])
        flags=self.policy.get("supplies",{}).get("purge",[])
        if not specs and not flags:return
        visible=self.m.observe(True)["player"]
        gear=visible["gear"]
        shatter=next((t["id"] for t in visible["skills"] if t["id"].startswith("T_RUNE:_SHATTER_AFFLICTIONS_")),None)
        for key in PLANS:
            rules=self.policy["battle"].get(key,{}).get("rules",[])
            rules[:]=[r for r in rules if not r["label"].startswith(("随身物品 · ","预防受伤 · ","铭文应对 · "))]
            if shatter and rules and flags:
                rules.insert(0,dict(label="铭文应对 · 解除危险状态",skill=shatter,interrupt=True,
                       self=True,recover=True,when=dict(any=[dict(effect=k) for k in flags])))
            for spec in reversed(specs):
                o=next((o for o in gear if o["worn"] and o["known"] and o.get("slot")=="TOOL"
                        and re.search(spec["name"],o["name"],re.I)),None)
                if o and rules:
                    instant=next((i for i,r in enumerate(rules) if r.get("skill")=="@regeneration"),len(rules))
                    charged=re.sub(r"\(\d+/(\d+ cooldown\))",r"(\1",o["name"])
                    rules.insert(instant,dict(label="随身物品 · "+spec["name"],skill="@item",item=charged,
                        when=spec["when"],interrupt=True,maxUses=1))
                    if spec.get("prevent"):
                        rules.insert(instant,dict(label="预防受伤 · "+spec["name"],skill="@item",item=charged,
                            when=spec["prevent"],interrupt=True,maxUses=1))

    def restore_capacity(self):
        """Try one instant cleanse before disposing of anything under a Strength penalty."""
        s=self.state
        p=s["player"]
        if (s["phase"]!="ready" or s["reason"] in ("paused","manual","low-life","time-limit")
                or p["load"]<=p["maxLoad"] or self.book.get("halt")
                or p.get("ground")=="unstable sand tunnel" or p.get("resources",{}).get("air",{}).get("suffocating")
                or any(k in p["effects"] for k in ("EFF_FROZEN","EFF_CONFUSED","EFF_SLEEP","EFF_SILENCED"))):
            return False
        cause=next((k for k in ("EFF_WEAKNESS_DISEASE","EFF_WOEFUL_DISEASE")
                    if p["effects"].get(k,{}).get("status")=="detrimental"),None)
        if not cause:return False
        view=self.m.observe(True)
        if view["rev"]!=s["rev"] or view["phase"]!="ready":return False
        tid=next((t["id"] for t in view["player"]["skills"]
                  if t["id"].startswith("T_RUNE:_SHATTER_AFFLICTIONS_") and t.get("mode")=="activated"
                  and t.get("instant") and not t.get("cooldown") and not t.get("short")),None)
        if not tid:return False
        def use(deadline,extra):
            extra.update(skill=tid,trigger=cause,loadBefore=p["load"],capacityBefore=p["maxLoad"])
            self.m.act("skill",skill=tid,self=True)
            q=self.state.get("player",{})
            extra.update(loadAfter=q.get("load"),capacityAfter=q.get("maxLoad"))
        self.stage("restore-capacity",use)
        t=self.state
        q=t.get("player",{})
        return (t["phase"]=="ready" and t["reason"]=="action" and t["actions"]==s["actions"]
                and marker(t)==marker(s) and q["hp"]>=p["hp"] and q["load"]==p["load"]
                and q["maxLoad"]>=q["load"] and cause not in q["effects"])

    def party_capacity(self):
        s=self.state
        cfg=self.policy.get("supplies",{})
        if (not cfg.get("partyReserve",{}).get("recoverCapacity") or s["phase"]!="ready" or enemies(s)
            or s["player"]["hp"]<.92*s["player"]["maxhp"] or self.book.get("halt")):return False
        view=call("growth-state",self.port)
        if view["rev"]!=s["rev"] or view["phase"]!="ready" or view.get("unsafe"):return False
        options=[(c,item) for c in view["player"].get("carriers",[]) if c.get("canControl") for item in c.get("capacityGear",[])
                 if item["maxLoad"]>=item["loadCeiling"]]
        if not options:return False
        carrier,item=max(options,key=lambda v:v[1]["maxLoad"]-v[1]["loadCeiling"])
        self.act("transfer",growth=True,receive=True,ref=item["ref"],index=item["index"],expect=item["name"],
                 member=carrier["index"],recipient=carrier["name"])
        end=self.state
        if (end["phase"]!="ready" or end["reason"]!="action" or enemies(end) or self.book.get("halt")
            or end["actions"]!=s["actions"] or marker(s)!=marker(end)
            or end["player"]["load"]>item["loadCeiling"] or end["player"]["hp"]<s["player"]["hp"]):return False
        return self.refit(item["ref"],item["name"])

    def offload(self):
        p=self.m.observe(True)["player"]
        cfg=self.policy.get("supplies",{})
        if p["load"]<p["maxLoad"]*cfg.get("trimAt",.7) or enemies(self.state) or self.state["phase"]!="ready":return False
        if p["hp"]<p["maxhp"]*.92:return False
        metals=[o for o in p["gear"] if o.get("extract") and o.get("known") and not o.get("worn")
                and o.get("quality") in cfg.get("extractQuality",["normal"]) and o.get("subtype") in cfg.get("extract",[])
                and o.get("subtype") not in cfg.get("preserve",[]) and o.get("weight",0)>0]
        if metals:
            item=max(metals,key=lambda o:o["weight"])
            def extract(deadline,extra):
                extra.update(expect=item["name"],ref=item["extract"],loadBefore=p["load"])
                self.m.act("extract",growth=True,index=item["index"],expect=item["name"],ref=item["extract"])
                extra.update(loadAfter=self.state["player"]["load"],
                    outcome=next((x for x in reversed(self.state.get("lines",[])) if "you extract " in x.lower()),None))
            self.stage("extract",extract)
            return self.state["phase"]=="ready" and self.state["player"]["load"]<p["load"]
        worn={o["slot"]:o for o in p["gear"] if o.get("worn") and o.get("slot")}
        def spare(o):
            if not o.get("recycle") or o.get("weight",0)<=0:return False
            if breathing_item(o) or o["name"]==self.book.get("airGear",{}).get("dry"):return False
            if o.get("subtype") in cfg.get("preserve",[]):return False
            if o.get("subtype") in cfg.get("exclude",[]):return True
            if o.get("slot") not in worn:return False
            old=worn[o["slot"]]
            # Keep ammunition, weapons of the equipped style and utility swaps.
            if o.get("slot") in ("MAINHAND","OFFHAND","QUIVER","TOOL","LITE"):return False
            if o.get("bonuses",{}).get("movement_speed",0)>0:return False
            if o.get("quality")=="normal" and self.m.gear_score(o)<self.m.gear_score(old):return True
            return False
        rows=[]
        remaining=p["load"]
        for o in sorted(filter(spare,p["gear"]),key=lambda x:-x["weight"]):
            rows.append(dict(index=o["index"],expect=o["name"],ref=o["recycle"]))
            remaining-=o["weight"]
            if len(rows)>=32 or remaining<p["maxLoad"]*cfg.get("reserve",.58):break
        if rows:self.act("recycle",items=rows)
        if rows:return True
        if p["load"]<p["maxLoad"]*.85 or not cfg.get("share"):return False
        available=[(c["maxLoad"]*.85-c["load"],c) for c in p.get("carriers",[])]
        if not available:return False
        room,carrier=max(available,key=lambda v:v[0])
        portable=[o for o in p["gear"] if o.get("share") and 0<o.get("weight",0)<=room
            and not breathing_item(o) and o.get("subtype") in cfg["share"] and not o.get("worn")
            and o.get("subtype") not in cfg.get("preserve",[]) and o["name"]!=self.book.get("airGear",{}).get("dry")
            and not o.get("bonuses",{}).get("movement_speed") and o.get("bonuses",{}).get("max_encumber",0)<=0]
        if not portable:portable=party_reserves(p,cfg,room,self.book.get("airGear",{}).get("dry"))
        if not portable:return False
        item=max(portable,key=lambda o:(o["weight"],-self.m.gear_score(o)))
        self.act("transfer",growth=True,ref=item.get("share") or item["reserveShare"],index=item["index"],expect=item["name"],
                 member=carrier["index"],recipient=carrier["name"])
        return self.state["phase"]=="ready" and self.state["player"]["load"]<p["load"]

    def lighten(self):
        """Recheck after every turn. Never destroy items or bypass inventory rules."""
        cfg=self.policy.get("supplies",{})
        rule=cfg.get("stash",{})
        s=self.state
        if not rule or s["zone"]=="wilderness" or enemies(s) or s["phase"]!="ready":return False
        p=s["player"]
        if p["hp"]<p["maxhp"]*.92 or p["load"]<=p["maxLoad"]:return False
        if self.upgrade():return True
        steps=0
        for _ in range(12):
            s=self.state
            if s["phase"]!="ready" or enemies(s) or s["reason"] in ("manual","paused") or self.book.get("halt"):break
            view=call("growth-state",self.port)
            if view["rev"]!=s["rev"] or view.get("unsafe") or view["phase"]!="ready":break
            p=view["player"]
            if p["hp"]<p["maxhp"]*.92 or p["load"]<=p["maxLoad"]*max(.75,min(1,rule.get("target",.92))):break
            if any(e.get("status")=="detrimental" and k not in ("EFF_INFUSION_COOLDOWN","EFF_RUNE_COOLDOWN","EFF_ENCUMBERED")
                   for k,e in p.get("effects",{}).items()):break
            rows=stash_candidates(p,cfg,self.book.get("airGear",{}).get("dry"))
            if not rows or sum(o["weight"] for o in rows[:12-steps])<p["load"]-p["maxLoad"]:break
            o=rows[0]
            self.act("store",growth=True,index=o["index"],ref=o["store"],expect=o["name"],x=p["x"],y=p["y"])
            end=self.state
            if end.get("player",{}).get("load",p["load"])>=p["load"]:break
            self.defer("背包暂存，可回收",item=o["name"],weight=o["weight"],action=end["actions"],session=self.session)
            steps+=1
            if end["reason"]!="action" or marker(s)!=marker(end) or end["player"]["hp"]<p["hp"]:break
        return steps>0

    def prepare(self):
        if self.state["phase"]!="ready" or enemies(self.state):return
        skills={t["id"]:t for t in self.m.observe(True)["player"]["skills"] if t.get("mode")=="sustained"}
        for tid in self.policy.get("sustains",[]):
            t=skills.get(tid)
            if t and not t["active"] and not t["cooldown"]:
                try:self.act("skill",skill=tid,self=True)
                except RuntimeError as exc:
                    if "Skill failed or unavailable" not in str(exc):raise
                    break
                if self.state["phase"]!="ready" or enemies(self.state):break

    def incident(self):
        """Resolve only identifiable threats in the public combat messages."""
        s=self.state
        p=s["player"]
        if enemies(s) or s["phase"]!="ready" or p["hp"]<.60*p["maxhp"]:return False
        lines=[line.lower() for line in s.get("lines",[])[-10:]]
        name=p["name"].lower()
        hit=next((line for line in reversed(lines) if " hits "+name+" for " in line),"")
        if not hit:return False
        if "trap hits " in hit and any(name+" triggers a trap" in line for line in lines):
            return not any(e.get("status")=="detrimental" for e in p["effects"].values())
        source=hit.split(" hits "+name+" for ",1)[0]
        owner=source.split("'s ",1)[0]
        if any(line.endswith(" killed "+owner+"!") for line in lines):return True
        if any("hostile spotted to the " in line for line in lines):
            return self.dodge()
        if ("'s " in source and not any(x in hit for x in ("firestorm","hurricane","poison gas"))
                and "EFF_SLOW" in p["effects"] and not any(e.get("status")=="detrimental" and
                    k not in ("EFF_SLOW","EFF_INFUSION_COOLDOWN","EFF_RUNE_COOLDOWN") for k,e in p["effects"].items())):
            if sum(" hits "+name+" for " in line for line in lines)>1 or p["hp"]<p["maxhp"]*.75:
                if not self.instant_aid() and p["hp"]<p["maxhp"]*.70:return False
            return self.dodge(cover=True)
        return False

    def approach_hint(self):
        s=self.state
        p=s["player"]
        lines=[line.lower() for line in s.get("lines",[])[-4:]]
        if enemies(s) or p["hp"]<.92*p["maxhp"] or len(lines)<2 or lines[-1]!=lines[-2]:return False
        hint=re.search(r"hostile spotted to the ([a-z]+) .*offscreen",lines[-1])
        if not hint:return False
        d=hint[1]
        x=int("east" in d)-int("west" in d)
        y=int("south" in d)-int("north" in d)
        if not (x or y):return False
        for i in range(4):
            s=self.state
            p=s["player"]
            if self.book.get("halt") or s["reason"] in ("manual","paused","time-limit") or "EFF_FROZEN" in p["effects"]:return False
            direction=hint_step(s,x,y)
            if not direction:return bool(i)
            self.act("move",dir=direction)
            if self.state["phase"]!="ready" or marker(self.state)!=marker(s):break
            q=self.state["player"]
            if q["hp"]<p["hp"]:
                self.state["reason"]="low-life" if q["hp"]<q["maxhp"]*self.policy["battle"].get("danger",.45) else "unseen-hit"
                return False
            if enemies(self.state) or (q["x"],q["y"])==(p["x"],p["y"]):break
        return True

    def write(self):
        s=self.state
        b=self.book
        b["current"]=summarize(s)
        b["updated"]=now().isoformat(timespec="seconds")
        b["exits"]=self.m.points()
        b["enemies"]=enemies(s)
        b["dialog"]=s.get("dialog")
        b["lines"]=s.get("lines",[])[-6:]
        atomic(self.file,json.dumps(b,ensure_ascii=False,separators=(",",":")))
        status=self.path.parent/"progress.json"
        if status.exists():
            progress=read(status)
            progress["phase"]="远征中" if not b.get("halt") else "诊断暂停"
            progress["updated"]=b["updated"]
            cleared={k:v["seconds"] for k,v in b["floors"].items() if v.get("done")}
            worst=max(cleared.values(),default=0)
            progress["campaign"]=dict(current=b["current"],cleared=len(cleared),times=cleared,
                deferred=len(b["deferred"]),visits=len(b["visits"]),quests=b["quests"],hero=self.hero,
                name=b["name"],started=b["started"],updated=b["updated"],halt=b.get("halt"),
                timings=timings(b))
            progress["summary"]=(f'{b["name"]} · {self.hero} 已到 {b["current"]["area"]}，'
                f'{b["current"]["level"]} 级，连续战役完成 {len(cleared)} 层，最长清层用时 {worst:.3f} 秒。')
            atomic(status,progress)

    def record(self,op,before,elapsed,category,extra):
        s=self.state
        self.remember()
        area=before["area"]
        item=dict(op=op,at=now().isoformat(timespec="microseconds"),driver=self.driver,session=self.session,area=area,end=summarize(s),
                  seconds=round(elapsed,6),category=category,actions=s["actions"]-before["actions"],**extra)
        if s.get("dialog"):item["dialog"]=s["dialog"].get("title") or s["dialog"].get("kind")
        if s.get("lines"):item["lastLine"]=s["lines"][-1]
        if op in ("clear","fight","floor") and s.get("cost"):item["cost"]=s["cost"]
        if category=="floor":
            f=self.book["floors"].setdefault(area,dict(seconds=0,actions=0))
            f["seconds"]=round(f["seconds"]+elapsed,6)
            f["actions"]+=item["actions"]
            f["reason"]=s["reason"]
            f["known"]=s.get("map",{}).get("known")
            if f["seconds"]>=10 or s["reason"]=="time-limit" or item.get("expired"):
                self.book["halt"]={"area":area,"seconds":f["seconds"],"at":item["at"],"reason":"time-limit"}
                f.update(done=False,reason="time-limit")
                atomic(self.path/"timeout.json",self.book["halt"])
            elif item.get("cleared"):
                f.update(done=True,level=s["player"]["level"],exits=self.m.points())
            if s["reason"] in ("low-life","tactics","combat-loop","route-loop","unseen-hit","policy-stop",
                               "unsafe","impaired","projectile","air","withdraw"):
                item["incident"]=dict(visible=enemies(s),lines=s.get("lines",[])[-5:])
                item["incident"]["effects"]=s["player"].get("effects",{})
        if area!=marker(s):
            self.book["visits"].append(dict(origin=area,to=marker(s),x=before["x"],y=before["y"],at=item["at"]))
        self.book["history"].append(item)
        self.last=item
        self.write()

    def remember(self):
        s=self.state
        notes=self.book.setdefault("atlas",{}).setdefault(marker(s),dict(locations={},people={}))
        for obj in s.get("map",{}).get("points",[]):
            if obj["symbol"]!="$":notes["locations"][f'{obj["x"]},{obj["y"]}']=obj
        for v in s.get("visible",[]):
            if not v["hostile"]:
                notes["people"][v["name"]]=dict(x=v["x"],y=v["y"],rank=v.get("rank"),turn=s["turn"])
        return notes

    def survey(self,interest=None,steps=16,radius=6):
        """Search mapped settlements for services and visible people, even without fog."""
        start=marker(self.state)
        notes=self.remember()
        visits=notes.setdefault("survey",[])
        known=set(notes["people"])
        for i in range(steps):
            s=self.state
            if marker(s)!=start or s["phase"]!="ready" or enemies(s) or s["reason"] in ("manual","paused"):break
            if interest and any(re.search(interest,v["name"],re.I) for v in s.get("visible",[])):break
            p=s["player"]
            origin=p["x"],p["y"]
            visits.append(list(origin))
            rows=s["map"]["rows"]
            reachable={origin:0}
            q=deque([origin])
            avoid={(v["x"],v["y"]) for v in notes["locations"].values() if v["symbol"]=="!"}
            while q:
                x,y=q.popleft()
                for dx,dy in ((0,1),(0,-1),(1,0),(-1,0),(-1,-1),(1,1),(-1,1),(1,-1)):
                    a,b=x+dx,y+dy
                    if not (0<=b<len(rows) and 0<=a<len(rows[b])) or rows[b][a]!=".":continue
                    if (a,b) in reachable or (a,b) in avoid:continue
                    reachable[a,b]=reachable[x,y]+1
                    q.append((a,b))
            fresh={k for k in reachable if all(max(abs(x-k[0]),abs(y-k[1]))>radius for x,y in visits)}
            if not fresh:
                notes["surveyEnd"]=s["turn"]
                break
            def value(pos):
                x,y=pos
                n=sum((a,b) in fresh for a in range(x-radius,x+radius+1,2)
                      for b in range(y-radius,y+radius+1,2))
                return n/(reachable[pos]+radius),-reachable[pos],x,y
            target=max(fresh,key=value)
            if not self.navigate(*target,"floor"):
                if enemies(self.state) or self.state["phase"]!="ready":break
                notes.setdefault("unreachable",[]).append(list(target))
                break
        self.write()
        return sorted(set(notes["people"])-known)

    def stage(self,op,fn,category="floor"):
        if self.book.get("halt"):raise RuntimeError("Expedition paused at the floor time limit")
        if self.state.get("winner"):raise RuntimeError("Campaign won")
        before=summarize(self.state)
        if category=="floor":
            f=self.book["floors"].get(before["area"],{})
            if f.get("done"):
                f["done"]=False
                # Include optional fights started after a sweep in its time
                # budget. Only deliberate exit travel has a separate clock.
                f["seconds"]=round(sum(h["seconds"] for h in self.book["history"] if h["area"]==before["area"]
                                        and h["category"] in ("floor","optional","revisit")),6)
                f["actions"]=sum(h["actions"] for h in self.book["history"] if h["area"]==before["area"]
                                 and h["category"] in ("floor","optional","revisit"))
            if self.state["zone"]=="wilderness":category="travel"
        left=10-self.book["floors"].get(before["area"],{}).get("seconds",0) if category=="floor" else 10
        if left<=0:raise RuntimeError("Floor time limit")
        expired=threading.Event()
        def interrupt():
            expired.set()
            try:call("pause",self.port,timeout=3)
            except (RuntimeError,OSError):pass
        watchdog=threading.Timer(left,interrupt) if category=="floor" else None
        if watchdog:watchdog.start()
        start=time.perf_counter()
        extra={}
        try:
            fn(start+left,extra)
        except BaseException as error:
            extra["error"]=str(error)
            try:self.m.state=self.m.observe()
            except Exception:pass
            raise
        finally:
            elapsed=time.perf_counter()-start
            if watchdog:
                watchdog.cancel()
                watchdog.join()
                if expired.is_set():extra["expired"]=True
            self.record(op,before,elapsed,category,extra)
        return self.state

    def act(self,verb,/,category="floor",**params):
        def do(deadline,extra):
            if self.state.get("zone")=="wilderness":
                params.setdefault("patrol",self.policy.get("travel",{}).get("patrol","skip"))
            extra.update(params)
            if verb in ("choose","button"):
                d=self.state.get("dialog") or {}
                entries=d.get("choices" if verb=="choose" else "buttons",[])
                extra["choice"]=next((v["text"] for v in entries if v["index"]==params.get("index")),"")
                extra["speaker"]=d.get("speaker") or d.get("title","")
            if "growth" in extra:extra["guardedGrowth"]=extra.pop("growth")
            self.m.act(verb,**params)
        return self.stage(verb,do,category)

    def walk(self,x,y,category="floor"):
        def move(d,e):
            e["target"]=[x,y]
            e["arrived"]=self.m.walk(x,y)
        return self.stage("walk",move,category)

    def run(self,task,category="floor",trigger=None,**options):
        def batch(deadline,extra):
            if trigger:extra["trigger"]=trigger
            if options.get("evadeShots"):extra["evadeShots"]=True
            opts=dict(self.policy["battle"]) if task in ("floor","fight","explore") else {}
            opts.update(options)
            opts["timeoutMs"]=max(1,int((deadline-time.perf_counter())*1000))
            self.m.do("run",task=task,**opts)
        return self.stage(task,batch,category)

    def clear(self):
        def sweep(deadline,extra):
            m=self.m
            grid=self.state.get("map",{})
            known=grid.get("cells") and grid["known"]==grid["cells"]
            m.seen.clear()
            m.floors.clear()
            m.growth.clear()
            m.clear(1,False,max(.0001,deadline-time.perf_counter()),develop=True)
            extra["cleared"]=bool(m.floors and self.state["reason"]=="floor-clear"
                                  and self.state["phase"]=="ready" and not enemies(self.state))
            if extra["cleared"] and known and self.state["zone"]!="wilderness":
                notes=self.remember()
                if not notes.get("surveyEnd") and not notes.get("objectiveVerified"):
                    extra["cleared"]=False
                    self.state["reason"]="survey-needed"
            extra["growth"]=[{k:v for k,v in g.items() if k not in ("ticket","candidates","removed")} for g in m.growth]
            if m.growth:
                offers=m.growth[-1].get("candidates",[])
                if offers:atomic(self.path/"offers.json",offers)
        return self.stage("clear",sweep)

    def patrol(self,limit=36):
        """Cover a mapped area. Re-check hostiles after every movement or pause."""
        start=marker(self.state)
        for _ in range(limit):
            s=self.state
            if marker(s)!=start or self.book.get("halt") or s["reason"] in ("manual","paused","low-life",
                    "weapon-unavailable","frozen","policy-stop","tactics","combat-loop","route-loop"):break
            if s["phase"]=="dialog":
                if not self.decide_dialog():break
                continue
            if s["phase"]!="ready":break
            if enemies(s):
                self.run("fight",limit=80)
                if self.state["reason"] not in ("clear","dialog","projectile","unseen-hit"):break
                continue
            if s["reason"] in ("projectile","impaired"):
                if not self.recover_control():break
                continue
            if s["reason"]=="unseen-hit" and not self.incident():break
            if s["player"]["hp"]<s["player"]["maxhp"]*.96:
                self.run("rest",limit=100)
                if self.state["player"]["hp"]<=s["player"]["hp"] and not enemies(self.state):break
                continue
            self.prepare()
            if enemies(self.state) or self.state["phase"]!="ready":continue
            notes=self.remember()
            if notes.get("surveyEnd") or notes.get("objectiveVerified"):
                self.clear()
                break
            before=self.state["actions"]
            self.survey(steps=1,radius=4)
            if before==self.state["actions"] and not notes.get("surveyEnd") and not enemies(self.state):break
        self.write()
        return self.status()

    def save(self):
        self.m.state=self.m.observe()
        if self.state["phase"]!="ready" or enemies(self.state):return False
        def perform(deadline,extra):
            ack=call("save",self.port,rev=self.state["rev"])
            wait=call("wait",self.port,rev=ack["rev"],timeout=30)
            if not wait["done"]:raise RuntimeError("Save did not complete")
            self.m.state=self.m.observe(True)
            if self.state.get("saveTiming"):extra["saveTiming"]=self.state["saveTiming"]
            self.book["quests"]=self.state.get("quests",[])
        self.stage("save",perform,"save")
        return True

    def defer(self,reason,**kwargs):
        p=self.state["player"]
        record=dict(area=marker(self.state),x=p["x"],y=p["y"],reason=reason,**kwargs)
        if record not in self.book["deferred"]:self.book["deferred"].append(record)
        self.write()

    def status(self):
        return dict(**summarize(self.state),elapsed=self.book["floors"].get(marker(self.state),{}).get("seconds",0),
                    enemies=[(a["name"],a["x"],a["y"],round(a["hp"])) for a in enemies(self.state)],
                    exits=self.m.points(),dialog=self.state.get("dialog"),lines=self.state.get("lines",[])[-3:])

    def navigate(self,x,y,category="travel"):
        seen=set()
        origin=marker(self.state)
        for _ in range(24):
            s=self.state
            if marker(s)!=origin or s["phase"]!="ready" or enemies(s) or s["reason"] in ("manual","paused"):break
            px,py=s["player"]["x"],s["player"]["y"]
            health=s["player"]["hp"]
            if (px,py)==(x,y):return True
            if (px,py) in seen:break
            seen.add((px,py))
            if s["zone"]=="wilderness" and any(max(abs(v["x"]-px),abs(v["y"]-py))<=1 for v in s.get("visible",[])):
                step=known_step(s,(x,y))
                if step is None:break
                self.act("move",category,dir=step)
                continue
            if max(abs(px-x),abs(py-y))==1:
                self.act("move",category,dir=5+x-px+(py-y)*3)
            else:
                self.walk(x,y,category)
                s=self.state
                if marker(s)!=origin or s["phase"]!="ready" or enemies(s) or s["reason"]!="arrived-or-interrupted":break
                if s["player"]["hp"]<health:break
                if (px,py)==(s["player"]["x"],s["player"]["y"]):
                    direction=known_step(s,(x,y))
                    if direction is None:break
                    self.act("move",category,dir=direction)
        return False

    def scout(self,steps=16,direction=(0,0),stop=True):
        """Explore connected edges of the revealed map, never sample a hidden grid."""
        start=marker(self.state)
        known=set(self.m.points())
        skipped=set()
        for _ in range(steps):
            s=self.state
            if (s["phase"]!="ready" or s["reason"] in ("paused","manual") or enemies(s)
                    or marker(s)!=start or self.book.get("halt")):break
            points=set(self.m.points())
            if stop and points-known:break
            p=s["player"]
            choices=frontiers(s,skipped,direction)
            if not choices:break
            _,x,y=max(choices)
            skipped.add((x,y))
            self.navigate(x,y,"travel" if s["zone"]=="wilderness" else "floor")
            if (p["x"],p["y"])==(self.state["player"]["x"],self.state["player"]["y"]):continue
        self.write()
        return sorted(set(self.m.points())-known)

    def move_on(self,point):
        name,x,y=point
        if not self.navigate(x,y):return False
        return self.take_stairs()

    def forward(self,point):
        """Only infer upward progression from a newly born character's start."""
        zone=self.state["zone"]
        mode=self.policy.get("travel",{}).get("directions",{}).get(zone)
        if mode is None and self.book["history"]:
            h=self.book["history"][0]
            v=h["end"]
            area,_,depth=h["area"].rpartition(":")
            if (zone==area and depth.isdecimal() and int(depth)>1 and v.get("level")==1
                    and v.get("turn")==0 and v.get("actions")==0 and h["area"]==v.get("area")):
                mode="up"
        if mode!="up":return descent(point)
        return (point["symbol"]=="<" and point.get("crossZone") is False and
                point["name"].casefold() in ("previous level","way to the previous level","stairs up","way up"))

    def exits(self):
        return [pt for pt in self.state["map"]["points"] if self.forward(pt)]

    def take_stairs(self):
        before=marker(self.state)
        self.act("stairs","transition")
        return self.finish_stairs(before)

    def finish_stairs(self,before):
        # The quest callback may cover the chest *after* the acknowledgement.
        # Re-read the actual top dialog. Never replay stairs, a failed keep,
        # an unknown dialog, or an action whose completion is uncertain.
        answered=False
        for _ in range(10):
            s=self.m.state=self.m.observe()
            if marker(s)!=before or s["phase"]!="dialog" or s["reason"] in ("paused","manual"):break
            d=s.get("dialog") or {}
            kind,title=d.get("kind"),d.get("title","")
            if kind in ("mod.dialogs.QuestPopup","mod.dialogs.LorePopup","mod.dialogs.UnlockDialog","engine.dialogs.Achievement"):
                verb,params="key",dict(key="EXIT")
            elif kind=="mod.dialogs.Chat" and not answered:
                idx=planned_choice(s,self.policy.get("dialogs",{}).get("answers",[]),on_stairs=True)
                if idx is None:break
                answered=True
                verb,params="choose",dict(index=idx)
            elif kind=="mod.dialogs.ShowEquipInven" and title.casefold().startswith("transmogrification chest"):
                self.chest()
                if marker(self.state)!=before or (self.state.get("dialog") or {}).get("kind")!=kind:break
                verb,params="key",dict(key="EXIT")
            elif kind=="engine.ui.Dialog" and title.casefold()=="transmogrification chest":
                buttons=d.get("buttons") or []
                if len(buttons)!=1 or buttons[0]["text"].casefold()!="close":break
                verb,params="button",dict(index=buttons[0]["index"])
            else:break
            rev=self.state["rev"]
            try:self.act(verb,"transition",**params)
            except RuntimeError as exc:
                new=self.state
                if ("stale state" not in str(exc) or new["rev"]<=rev or new["phase"]!="dialog" or
                        (new.get("dialog") or {}).get("kind")==kind or marker(new)!=before):raise
        else:self.m.state=self.m.observe()
        if marker(self.state)==before:return False
        notes=self.remember()
        for key in ("survey","surveyEnd","objectiveVerified","unreachable"):notes.pop(key,None)
        if self.state["phase"]=="ready":self.refresh_tools()
        return True

    def chest(self):
        # Use only identified equipment. Preserve rare or useful pieces in
        # the pack. Don't change a slot just because its weighted sum is high.
        def review(deadline,extra):
            p=self.m.observe(True)["player"]
            carried=p["load"]
            worn={o["location"]:o for o in p["gear"] if o.get("worn")}
            kept,other=[],[]
            cfg=self.policy.get("supplies",{})
            def priority(o):
                return (not o.get("known") or o.get("quality") in ("unique","randart"),
                        o.get("quality")=="rare",self.m.gear_score(o))
            for o in sorted(p["gear"],key=priority,reverse=True):
                if not o.get("chest"):continue
                slot=o.get("slot")
                old=worn.get(slot)
                valuable=o.get("quality") in ("rare","unique","randart") or not o.get("known")
                compatible=old and old.get("subtype")==o.get("subtype")
                promising=slot and ((not old and slot in cfg.get("openSlots",[])) or compatible and (
                    self.m.gear_score(o)>self.m.gear_score(old) or
                    (o.get("combat",{}).get("range") or 0)>(old.get("combat",{}).get("range") or 0)))
                utility=breathing_item(o) or o.get("type") in ("scroll","inscription") or (o.get("bonuses",{}).get("movement_speed") or 0)>0
                excluded=o.get("subtype") in cfg.get("exclude",[])
                weight=o.get("weight",0)
                spare=carried+weight<=p["maxLoad"]*cfg.get("capacity",.82)
                if not o.get("known") or (valuable and (spare or o.get("quality")!="rare" and
                        not excluded and carried+weight<=p["maxLoad"]*.97)) or (promising or utility) and spare and not excluded:
                    self.m.act("keep",index=o["index"],expect=o["name"])
                    kept.append(o["name"])
                    carried+=weight
                else:other.append(o["name"])
            extra.update(kept=kept,transmute=other)
        self.stage("review-chest",review,"transition")

    def water_gear(self,restore=False):
        s=self.state
        if s["phase"]!="ready" or enemies(s) or s["zone"]=="wilderness":return False
        p=self.m.observe(True)["player"]
        air=p.get("resources",{}).get("air",{})
        if air.get("terrain",0)<0 or air.get("suffocating") or p["hp"]<p["maxhp"]*.92:return False
        cur=self.book.get("airGear")
        if restore:
            if not cur or s["map"]["rows"][p["y"]][p["x"]]=="~":return False
        elif air.get("water") or cur:return False
        g=call("growth",self.port,op="review",rev=s["rev"],full=True)
        if g.get("stop"):return False
        def qualifies(r):
            if not r.get("wearable") or not r.get("replaces") or r["slot"] not in ("BODY","HEAD","LITE","BELT","CLOAK","FEET","NECK"):return False
            if restore:return (r["name"],r["slot"],r["replaces"])==(cur["dry"],cur["slot"],cur["wet"])
            return any(not o["worn"] and not o.get("chest") and o["name"]==r["name"] and breathing_item(o)
                       for o in p["gear"])
        choices=[r for r in g.get("candidates",[]) if qualifies(r)]
        if not choices:return False
        best=max(choices,key=lambda r:r.get("gain") or 0)
        if sum(o["name"]==best["name"] for o in p["gear"])!=1:return False
        if sum(o["name"]==best["replaces"] for o in p["gear"])!=1:return False
        def change(deadline,extra):
            result=call("growth",self.port,rev=s["rev"],op="apply",ticket=g["ticket"],wear=[best["ref"]],
                        recycleReplaced=False,budgetMs=max(1,int((deadline-time.perf_counter())*1000)))
            self.m.state=self.m.observe(True)
            extra.update(worn=result.get("worn"),delta=best["delta"])
            if result.get("overload"):extra["overload"]=self.state["overload"]=result["overload"]
            if result.get("worn"):
                if restore:self.book.pop("airGear",None)
                else:self.book["airGear"]=dict(wet=best["name"],dry=best["replaces"],slot=best["slot"],zone=s["zone"])
            if result.get("stop"):self.state["reason"]=result["stop"]
        self.stage("restore-dry" if restore else "water-breathing",change)
        return bool(self.last.get("worn") and self.state["phase"]=="ready" and not enemies(self.state)
                    and self.state["reason"]=="action" and (restore or self.state["player"]["resources"]["air"].get("water")))

    def refit(self,ref,name,position=1):
        """One explicitly selected upgrade at a safe stop. Keep the old item."""
        if type(ref)!=int or ref<1 or not name or type(position)!=int or position<1:
            raise ValueError("Select a simulated item and position")
        def change(deadline,extra):
            rev=self.state["rev"]
            g=call("growth",self.port,op="review",rev=rev,full=True)
            choice=next((r for r in g.get("candidates",[]) if r["ref"]==ref and r["name"]==name
                         and r.get("position",1)==position and r["wearable"]),None)
            if g.get("stop") or not choice:raise ValueError("Unsafe or changed fitting choice")
            result=call("growth",self.port,rev=rev,op="apply",ticket=g["ticket"],wear=[ref],
                        recycleReplaced=False,budgetMs=max(1,int((deadline-time.perf_counter())*1000)))
            self.m.state=self.m.observe(True)
            extra.update(worn=result.get("worn"),delta=choice["delta"])
            if result.get("overload"):extra["overload"]=self.state["overload"]=result["overload"]
            if result.get("stop"):self.state["reason"]=result["stop"]
        self.stage("refit",change)
        return bool(self.last.get("worn") and self.state["phase"]=="ready" and not enemies(self.state)
                    and self.state["reason"]=="action")

    def upgrade(self):
        # Strict upgrades with a known weapon type are safe to try without
        # changing the combat style. Compare the actual worn gear again after.
        g=call("growth",self.port,op="review",full=True,rev=self.state["rev"])
        if g.get("stop"):return False
        def score(r):
            delta=r["delta"]
            if not r["wearable"] or not r.get("replace") or r.get("gain") is None:return 0
            if r["slot"] not in ("MAINHAND","QUIVER") or r.get("reason")!="manual-slot":return 0
            if any(v<0 for k,v in delta.items() if k not in ("bonuses.fatigue","combat.physspeed","combat.shots_left")):return 0
            if delta.get("combat.physspeed",0)>0 or delta.get("bonuses.fatigue",0)>0:return 0
            return (r["gain"] or 0)+8*delta.get("combat.range",0)
        rows=[r for r in g.get("candidates",[]) if score(r)>0]
        if not rows:return False
        best=min(rows,key=lambda r:(r.get("forecast",{}).get("overBy",0),-score(r)))
        def wear(deadline,extra):
            s=call("growth",self.port,rev=self.state["rev"],op="apply",ticket=g["ticket"],wear=[best["ref"]],
                   budgetMs=max(1,int((deadline-time.perf_counter())*1000)))
            self.m.state=self.m.observe()
            extra["worn"]=s.get("worn")
            if s.get("overload"):extra["overload"]=self.state["overload"]=s["overload"]
            if s.get("stop"):self.m.state["reason"]=s["stop"]
        self.stage("upgrade",wear)
        return True

    def choose(self,pattern,category="floor"):
        # A reward popup can be stacked above a chat after movement.
        # Re-read the visible choices and never replay a stale index.
        self.m.state=self.m.observe()
        d=self.state.get("dialog") or {}
        for key,verb in (("choices","choose"),("buttons","button")):
            for choice in d.get(key,[]):
                if re.search(pattern,choice["text"],re.I):
                    self.act(verb,category,index=choice["index"])
                    return True
        return False

    def decide_dialog(self):
        self.m.state=self.m.observe()
        d=self.state.get("dialog") or {}
        kind=d.get("kind","").split(".")[-1]
        if kind=="PartyRewardSelector" and "member to receive the reward" in d.get("title","").lower():
            return self.choose(r"^(?:[a-z]\)\s*)?"+re.escape(self.state["player"]["name"])+r"$")
        if kind in ("QuestPopup","LorePopup","UnlockDialog","Achievement"):
            self.act("key",key="EXIT")
            return True
        if kind=="Chat":
            choices=d.get("choices",[])
            answers=self.policy.get("dialogs",{}).get("answers",[])
            if any(v.get("speaker")==d.get("speaker") for v in answers):
                idx=planned_choice(self.state,answers)
                if idx is None:return False
                self.act("choose",index=idx)
                return True
            if len(choices)==1 and self.choose(r"thank you|farewell|goodbye|\btake care[.!]?$"):return True
            if self.choose(r"lead on.*protect"):return True
            if "please let me reward you" in d.get("text","").casefold():
                # Only accept an explicit permanent stat bonus. A new skill,
                # category or a different quest requires its own decision.
                stats=self.policy.get("level",{}).get("stats",[])
                prefs=self.policy.get("dialogs",{}).get("escortStats",stats)
                for stat in dict.fromkeys(prefs):
                    pattern=r"(?:[a-z]\)\s*)?\[?Improve "+re.escape(stat)+r"\w* by \+[1-9][0-9]*\]?"
                    entry=next((v for v in choices if re.fullmatch(pattern,v["text"],re.I)),None)
                    if entry:
                        self.act("choose",index=entry["index"])
                        return True
        if kind=="Dialog" and len(d.get("buttons",[]))==1 and d["buttons"][0]["text"].lower()=="close":
            return self.choose(r"^close$")
        if kind=="Dialog" and "open the chest" in d.get("text","").casefold():
            return self.choose(r"^open$")
        if d.get("title")=="Easy!":return self.choose(r"^Stay there")
        return False

    def recover_control(self):
        s=self.state
        p=s["player"]
        if s["reason"]=="projectile" and not enemies(s):
            if s["phase"]!="ready" or p["hp"]<.8*p["maxhp"]:return False
            # Check actual spotted projectiles again. Never blind-wait or
            # infer a landing from messages about an earlier attack.
            recent=0
            for v in reversed(self.book["history"]):
                if v["area"]!=marker(s):break
                if v.get("evadeShots"):recent+=1
                elif v["actions"]:break
                if recent>=3:return False
            self.run("fight",limit=1,stopEnemy=True,evadeShots=True)
            step=self.state
            if step["phase"]!="ready":return False
            if step["reason"]=="clear":return True
            if step["reason"]!="budget":return False
            after=step["player"]
            if after["hp"]<p["hp"]:
                step["reason"]="low-life" if after["hp"]<after["maxhp"]*self.policy["battle"].get("danger",.45) else "unseen-hit"
                return False
            moved=(p["x"],p["y"])!=(after["x"],after["y"])
            if not moved:step["reason"]="projectile"
            return moved
        if s["reason"] not in ("impaired","frozen","weapon-unavailable"):return False
        roots=("EFF_FROZEN","EFF_DISARMED","EFF_PINNED","EFF_PSIONIC_BIND","EFF_SPYDRIC_POISON")
        if any(k in p["effects"] for k in roots):
            if self.instant_aid() and self.state["phase"]=="ready":
                current=self.state["player"]
                if not any(k in current["effects"] for k in roots):return True
        if "EFF_FROZEN" in self.state["player"]["effects"]:
            if not self.break_ice():return False
            s=self.state
            turn=s["turn"]
            previous=self.book.get("lastFreeze",{})
            self.book["lastFreeze"]=dict(area=marker(s),turn=turn)
            self.write()
            cfg=self.policy.get("travel",{}).get("breakIce",{})
            if (cfg.get("retreatOnRepeat") and previous.get("area")==marker(s)
                    and 0<=turn-previous["turn"]<=240 and enemies(s)):
                self.state["reason"]="withdraw"
            return True
        for _ in range(8):
            p=self.state["player"]
            turns=[e.get("turns",99) for k,e in p.get("effects",{}).items()
                   if any(token in k for token in ("BLIND","CONFUS","DAZED","DISARMED","PINNED"))]
            if "EFF_PINNED" in p["effects"] and (enemies(self.state) or p["hp"]<p["maxhp"]*.92):return False
            if not turns:return self.state["reason"] not in ("impaired","weapon-unavailable","frozen")
            if self.state["phase"]!="ready" or not controlled_wait(self.state,turns):return False
            before=p["hp"]
            self.act("wait")
            if self.state["player"]["hp"]<before-p["maxhp"]*.12:return False
        return False

    def break_ice(self):
        cfg=self.policy.get("travel",{}).get("breakIce",{})
        if not cfg:return False
        floor=max(.6,self.policy["battle"].get("danger",.45),cfg.get("minLife",.65))
        origin=marker(self.state)
        for _ in range(min(6,cfg.get("maxTurns",4))):
            s=self.state
            p=s["player"]
            if (s["phase"]!="ready" or s["reason"] in ("manual","paused","air","low-life","time-limit")
                or marker(s)!=origin or self.book.get("halt") or p["hp"]<p["maxhp"]*floor
                or p.get("ground")=="unstable sand tunnel" or p.get("resources",{}).get("air",{}).get("suffocating")
                or any(k in p["effects"] for k in ("EFF_BLINDED","EFF_CONFUSED","EFF_SLEEP","EFF_SUFFOCATING"))):return False
            frozen=p["effects"].get("EFF_FROZEN")
            if not frozen:return True
            self.act("break-ice",x=p["x"],y=p["y"],minLife=floor)
            t=self.state
            if t["phase"]!="ready" or t["reason"]!="action" or marker(t)!=origin or self.book.get("halt"):return False
            q=t["player"]
            if q["hp"]<q["maxhp"]*floor or p["hp"]-q["hp"]>.12*p["maxhp"]:
                t["reason"]="low-life" if q["hp"]<q["maxhp"]*floor else "unseen-hit"
                return False
            if (p["x"],p["y"])!=(q["x"],q["y"]) or t["actions"]<=s["actions"]:return False
            if "EFF_FROZEN" not in q["effects"]:return True
            t["reason"]="frozen"
        return False

    def instant_aid(self,after_alarm=False):
        """Try only known instant self-cures. No movement, attack or turn below the danger gate."""
        if self.state["phase"]!="ready":return False
        p=self.m.observe(True)["player"]
        ready=sorted(t["id"] for t in p["skills"] if not t.get("cooldown") and t.get("mode")!="passive")
        urgent=("CONFUSED","BLIND","FROZEN","DISARMED","PINNED","PSIONIC_BIND","CURSE","HURRICANE","HEX","STUNNED","DISEASE","POISON","BURNING","EFF_CUT","IMPLODING")
        updated=False
        purge=set(self.policy.get("supplies",{}).get("purge",[]))
        for prefix in ("T_RUNE:_SHATTER_AFFLICTIONS_","T_THALOREN_WRATH","T_INFUSION:_HEALING_","T_RUNE:_SHIELDING_","T_INFUSION:_WILD_"):
            p=self.state["player"]
            harm=any(v.get("status")=="detrimental" and (k in purge or any(x in k for x in urgent))
                     for k,v in p["effects"].items())
            if "SHATTER" in prefix and not harm:continue
            if prefix=="T_THALOREN_WRATH" and ("EFF_REGENERATION" in p["effects"] or "EFF_FROZEN" in p["effects"]
                                              or p["hp"]>.8*p["maxhp"]):continue
            if "SHIELDING" in prefix and (p.get("shield") or 0)>0:continue
            if "HEALING" in prefix:
                threshold=.92 if "EFF_PINNED" in p["effects"] else .75
                if "EFF_FROZEN" in p["effects"] or p["hp"]>threshold*p["maxhp"]:continue
            if "WILD" in prefix and "EFF_PAIN_SUPPRESSION" in p["effects"]:continue
            # A low-life stop may take place before the player's regeneration
            # tick. Give a verified alarm one defensive response on recovery.
            if not harm and p["hp"]>=p["maxhp"]*(.75 if after_alarm else .6):break
            tid=next((tid for tid in ready if tid.startswith(prefix)),None)
            if not tid:continue
            before=self.state["actions"]
            try:self.act("skill",skill=tid,self=True)
            except RuntimeError as e:
                if "Skill failed or unavailable" not in str(e):raise
                continue
            if self.state["phase"]!="ready" or self.state["actions"]!=before:return False
            updated=True
        return updated

    def stabilize(self):
        state=self.state
        alarm=state.get("lastDanger",{})
        protect=(alarm.get("at")==state["actions"] and alarm.get("phase")=="ready"
                 and alarm.get("hp",0)<alarm.get("threshold",0) and bool(enemies(state)))
        helped=self.instant_aid(after_alarm=protect)
        p=self.state["player"]
        if helped and p["hp"]>=p["maxhp"]*max(.55,self.policy["battle"].get("danger",.45)):return True
        if self.state["phase"]=="ready" and self.state.get("reason")=="action":self.state["reason"]="low-life"
        return False

    def surface(self):
        """Get out of the water once. Do not immediately repeat the unsafe route."""
        origin=marker(self.state)
        for _ in range(8):
            s=self.state
            path=air_path(s)
            if not path:break
            p=s["player"]
            self.act("move",dir=path[0])
            v=self.state["player"]
            if (marker(self.state)!=origin or self.state["phase"]!="ready" or enemies(self.state)
                    or v["hp"]<p["hp"] or (v["x"],v["y"])==(p["x"],p["y"])):break
            if self.state["map"]["rows"][v["y"]][v["x"]]==".":break
        self.defer("自动路线消耗空气，取得呼吸能力或规划安全路线后回访")
        self.state["reason"]="air"

    def protected_tumble(self):
        """If no stairs are reachable, try one guarded reposition, then verify the landing."""
        s=self.state
        p=s["player"]
        battle=self.policy["battle"]
        if (s["reason"]!="withdraw" or self.book.get("halt")
            or self.policy.get("travel",{}).get("protectedTumble") is not True
            or "EFF_PAIN_SUPPRESSION" in p["effects"] or p.get("shield")
            or retreat_path(s) is not None):return False
        threats=retreat_threats(s,battle)
        if not threats or len(threats)<3:return False
        def ready():
            full=self.m.observe(True)
            if full["rev"]!=self.state["rev"]:return {}
            return {t["id"]:t for t in full["player"]["skills"]
                    if t.get("instant") and t["mode"]=="activated" and not t.get("cooldown")
                    and not t.get("blocked") and not t.get("short")}
        def stable(x,y):
            v=self.state
            q=v["player"]
            return (not self.book.get("halt") and v["phase"]=="ready" and v["reason"]=="action"
                    and marker(v)==marker(s) and v["actions"]==s["actions"] and v["turn"]==s["turn"]
                    and (q["x"],q["y"])==(x,y) and q["hp"]>=p["hp"] and q["maxhp"]==p["maxhp"]
                    and "EFF_PAIN_SUPPRESSION" in q["effects"])
        skills=ready()
        wild=next((k for k in sorted(skills) if k.startswith("T_INFUSION:_WILD_")),None)
        spot=skills.get("T_TUMBLE",{}).get("landing")
        if not wild or not spot:return False
        x,y=spot["x"],spot["y"]
        distances={pos:max(abs(x-pos[0]),abs(y-pos[1])) for pos in threats}
        if (min(distances.values())<=min(threats.values())
            or any(distances[pos]<d for pos,d in threats.items())):return False
        self.act("skill",skill=wild,self=True)
        if (not stable(p["x"],p["y"]) or retreat_threats(self.state,battle)!=threats
            or ready().get("T_TUMBLE",{}).get("landing")!=spot):return False
        self.act("skill",skill="T_TUMBLE",x=x,y=y)
        if not stable(x,y):return False
        after=retreat_threats(self.state,battle)
        return after is not None and after.items()<=distances.items()

    def withdraw(self):
        """Keep the hard danger threshold in force throughout a planned exit."""
        start=marker(self.state)
        tried_tumble=False
        floor=self.policy.get("battle",{}).get("danger",.45)
        seen=set()
        for _ in range(20):
            s=self.state
            if marker(s)!=start or s["phase"]!="ready" or s["reason"] in ("paused","manual","air") or self.book.get("halt"):return False
            p=s["player"]
            if p["hp"]<p["maxhp"]*floor:
                self.instant_aid()
                return False
            blocked=("EFF_FROZEN","EFF_PINNED","EFF_PSIONIC_BIND","EFF_SPYDRIC_POISON","EFF_CONFUSED","EFF_BLINDED")
            if "EFF_SUFFOCATING" in p["effects"]:return False
            if any(k in p["effects"] for k in blocked):
                self.instant_aid()
                if self.state["phase"]!="ready":return False
                if "EFF_FROZEN" in self.state["player"]["effects"] and not self.break_ice():return False
                s=self.state
                p=s["player"]
                if any(k in p["effects"] for k in blocked) or p["hp"]<p["maxhp"]*floor:return False
            here=p["x"],p["y"]
            if here in seen:return False
            seen.add(here)
            path=retreat_path(s)
            if path is None:return False
            if not path:
                self.defer("受围时撤回上一层，强化后重返",threats=[e["name"] for e in enemies(s)])
                if not self.take_stairs():return False
                if self.state["phase"]!="ready" or enemies(self.state) or self.state["zone"]!=s["zone"] or self.state["depth"]>=s["depth"]:return False
                if any(k in self.state["player"]["effects"] for k in ("EFF_CUT","EFF_BURNING","EFF_POISONED","EFF_IMPLODING")):
                    self.instant_aid()
                if self.state["phase"]!="ready" or enemies(self.state):return False
                self.run("rest",limit=180)
                if (self.state["phase"]!="ready" or enemies(self.state) or self.state["reason"] in
                        ("air","paused","manual","low-life","death","unsafe","time-limit")):return False
                current=self.state["player"]
                if current["hp"]<current["maxhp"]*.92 or any(k in current["effects"] for k in (
                        "EFF_CUT","EFF_BURNING","EFF_POISONED","EFF_IMPLODING","EFF_SUFFOCATING")):return False
                if not self.save():return False
                self.state["reason"]="withdrawn"
                return True
            hp=p["hp"]
            if not tried_tumble and len(path)>=2 and enemies(s):
                tried_tumble=True
                eligible=any(t["id"]=="T_TUMBLE" and not t.get("cooldown") and not t.get("short")
                             and not t.get("blocked") for t in self.m.observe(True)["player"]["skills"])
                if eligible:
                    _,x,y=path[1]
                    try:self.act("skill",skill="T_TUMBLE",x=x,y=y)
                    except RuntimeError as exc:
                        if not any(w in str(exc) for w in ("Choose a visible tile","Skill failed or unavailable")):raise
                        return False
                    if (self.state["player"]["x"],self.state["player"]["y"])!=(x,y):return False
                    continue
            direction,x,y=path[0]
            self.act("move",dir=direction)
            nxt=self.state["player"]
            if (nxt["x"],nxt["y"])!=(x,y) or hp-nxt["hp"]>.12*p["maxhp"]:return False
        return False

    def dodge(self,cover=False):
        s=self.state
        p=s["player"]
        if enemies(s) or p["hp"]<p["maxhp"]*max(.6,self.policy["battle"].get("danger",.45)):return False
        turns=0
        for step in reversed(self.book["history"]):
            if step["op"]=="dodge":turns+=1
            elif step["actions"]:break
        if turns>=5:return False
        hint=next((m[1] for text in reversed(s.get("lines",[])[-8:])
                   if (m:=re.search(r"hostile spotted to the ([a-z]+)",text.lower()))),"")
        vx=int("east" in hint)-int("west" in hint)
        vy=int("south" in hint)-int("north" in hint)
        rows=s["map"]["rows"]
        skip={(v["x"],v["y"]) for v in s["map"]["points"] if v["symbol"]=="!"}
        skip.update((v["x"],v["y"]) for v in s.get("visible",[]))
        recent={(e["end"]["x"],e["end"]["y"]) for e in self.book["history"][-12:]
                if e["op"]=="dodge" and e["area"]==marker(s)}
        choices=[]
        for direction in (1,2,3,4,6,7,8,9):
            dx,dy=(direction-1)%3-1,1-(direction-1)//3
            x,y=p["x"]+dx,p["y"]+dy
            if (x,y) in skip or not (0<=y<len(rows) and 0<=x<len(rows[y])) or rows[y][x]!=".":continue
            cross=abs(dx*vy-dy*vx)
            score=3*cross-dx*vx-dy*vy
            if (x,y) in recent:score-=6
            if not hint and cover:
                score+=sum(row[max(0,x-1):x+2].count("#") for row in rows[max(0,y-1):y+2])
            if 0<=y+vy<len(rows) and 0<=x+vx<len(rows[y]) and rows[y+vy][x+vx]=="#":score+=2
            choices.append((score,direction))
        if choices and (hint or cover):
            direction=max(choices)[1]
            def sidestep(deadline,extra):
                extra.update(direction=direction,fromDirection=hint)
                self.m.act("move",dir=direction)
            self.stage("dodge",sidestep)
        elif p["hp"]>p["maxhp"]*.8:self.act("wait")
        else:return False
        return True

    def follow(self,limit=20,loot=True,checkpoint=True,until_exit=False,waypoint=None):
        """Advance across discovered, unambiguous exits. Stop for a new decision."""
        tried=set()
        prepared=set()
        hints=0
        repositioned=set()
        for _ in range(limit):
            s=self.state
            if self.book.get("halt") or s.get("winner") or s.get("overload") or s["reason"] in ("paused","manual"):break
            if s["zone"]=="wilderness":break
            if s["zone"]=="eidolon-plane":break
            if s.get("player",{}).get("ground")=="unstable sand tunnel":
                # Never use a long recovery, gear change or supply sequence here.
                if s["phase"]!="ready" or s["reason"] in ("passage-risk","passage-blocked","air","low-life"):break
                self.run("floor")
                if self.state["reason"]!="floor-clear":break
                continue
            if s["reason"]=="withdraw":
                if marker(s) not in repositioned and self.protected_tumble():
                    repositioned.add(marker(s))
                    continue
                if self.state is s and self.withdraw():break
                if self.state["phase"]=="ready" and self.state["reason"] in ("action","arrived-or-interrupted"):
                    self.state["reason"]="withdraw-interrupted"
                break
            if s["reason"]=="air":
                self.surface()
                if self.water_gear():continue
                break
            if s["phase"]=="dialog":
                if not self.decide_dialog():break
                continue
            if s["phase"]!="ready":break
            key=(marker(s),s["player"]["x"],s["player"]["y"],s["actions"],s["reason"],s["player"].get("load"))
            if key in tried:break
            tried.add(key)
            f=self.book["floors"].get(marker(s),{})
            if self.book.get("airGear") and s["zone"]!=self.book["airGear"]["zone"] and not enemies(s):
                if self.water_gear(restore=True):continue
            if s["reason"]=="refit-interrupted" or self.state.get("overload"):break
            if s["reason"]=="encumbered" or s["player"]["load"]>s["player"]["maxLoad"]:
                if self.restore_capacity():continue
                if self.state is not s:break
                if self.party_capacity():continue
                if self.state is not s:break
                if self.offload() or self.lighten():continue
                break
            if not f.get("done") or enemies(s):
                if marker(s) not in prepared and not enemies(s) and s["reason"] in ("ready","action","saved"):
                    if supplies.supply(self):continue
                    prepared.add(marker(s))
                    self.prepare()
                    if self.state["phase"]!="ready":break
                    s=self.state
                if s["reason"]=="low-life":
                    if self.stabilize():continue
                    break
                if s["reason"] in ("projectile","impaired","weapon-unavailable","frozen"):
                    if self.recover_control():continue
                    break
                if s["reason"]=="route-loop" and hints<2 and self.approach_hint():
                    hints+=1
                    continue
                if s["reason"] in ("combat-loop","route-loop","policy-stop","low-life","manual","tactics"):break
                if s["reason"] in ("unsafe","unseen-hit"):
                    if s["reason"]=="unsafe" and not enemies(s) and "hostile spotted" in " ".join(s.get("lines",[])[-1:]).lower():
                        self.run("fight",limit=1)
                        if self.state["reason"]=="projectile":continue
                        if self.state["phase"]!="ready" or enemies(self.state):break
                    if enemies(s) or s["player"]["hp"]<s["player"]["maxhp"]*.6:break
                    if s["reason"]=="unseen-hit":
                        if not self.incident():break
                        if enemies(self.state):
                            if (self.book.get("halt") or self.book["history"][-1]["op"]!="dodge"
                                or not dodge_contact(s,self.state,self.policy["battle"])):break
                            self.run("fight",limit=30,trigger="dodge-contact")
                            if self.state["reason"]!="clear":break
                    elif self.state["reason"]!="clear":self.run("rest",limit=150)
                    if self.state["phase"]!="ready" or enemies(self.state):break
                self.clear()
                if self.state["reason"] in ("encumbered","air","withdraw"):continue
                if self.state["reason"]=="survey-needed":
                    self.patrol()
                    if self.state["reason"]!="floor-clear":break
                if self.state["phase"]=="ready" and self.state["reason"] not in ("floor-clear","unsafe","unseen-hit","projectile","impaired","low-life","frozen","weapon-unavailable","route-loop"):break
                continue
            if supplies.supply(self) or self.offload() or supplies.inscribe(self) or self.upgrade():continue
            exits=[]
            chests=[]
            gates=named_gates(s,waypoint)
            for pt in s["map"]["points"]:
                name,x,y=pt["name"],pt["x"],pt["y"]
                desc=name.casefold()
                if self.forward(pt):
                    exits.append((name,x,y))
                elif (name,x,y) not in gates and pt["symbol"]==">" and (pt.get("crossZone") or "way to" in desc) and not re.search(r"world\s*map|previous|surface|return",desc):
                    self.defer("跨区入口，需明确路线",point=pt)
                if "chest" in desc and "opened" not in desc and pt["symbol"]=="*":
                    chests.append((name,x,y))
                if "sealed" in desc or pt["symbol"]=="!":
                    self.defer("需要单独处理",point=pt)
            if loot and chests and s["player"]["hp"]>.92*s["player"]["maxhp"]:
                name,x,y=min(chests,key=lambda e:math.dist((e[1],e[2]),(s["player"]["x"],s["player"]["y"])))
                self.prepare()
                if enemies(self.state) or self.state["phase"]!="ready":continue
                self.navigate(x,y,"floor")
                if self.state["phase"]!="dialog" and not enemies(self.state):break
                continue
            for chest in chests:self.defer("未开宝箱",point=chest)
            if loot and chests:break
            if (checkpoint or gates or len(exits)!=1) and not self.save():break
            if gates or len(exits)!=1:break
            if not self.move_on(exits[0]):
                if not exit_contact(s,self.state,self.policy["battle"]):break
                # Re-enter the normal floor loop. A new sweep must confirm
                # clear, loot and save again before the staircase is used.
                continue
            if until_exit:break
        self.write()
        return self.status()


def exit_contact(before,after,battle):
    if (not battle.get("plan") or battle.get("stopEnemy") or marker(before)!=marker(after)
        or after["phase"]!="ready" or after["reason"]!="arrived-or-interrupted"
        or after["actions"]<=before["actions"] or enemies(before)):return False
    p=after["player"]
    foes=enemies(after)
    return (len(foes)==1 and 0<(foes[0].get("rank") or 0)<=3
            and p["hp"]>=max(before["player"]["hp"],p["maxhp"]*max(.92,battle.get("danger",.45)))
            and not any(e.get("status")=="detrimental" for e in p["effects"].values())
            and not p.get("resources",{}).get("air",{}).get("suffocating")
            and p.get("ground")!="unstable sand tunnel")


def controlled_wait(s,turns):
    """Wait one action at a time while a short impairment wears off."""
    p=s["player"]
    foes=enemies(s)
    hp=p["hp"]/max(p["maxhp"],1)
    if hp<.8 or len(foes)>2 or max(turns)>7 or any(v.get("rank",1)>=4 for v in foes):return False
    if any(k in p["effects"] for k in ("EFF_FROZEN","EFF_HURRICANE","EFF_BURNING")):return False
    if len(foes)<=1 and max(turns)<=4:return True
    far=all(max(abs(v["x"]-p["x"]),abs(v["y"]-p["y"]))>=3 for v in foes)
    covered=any(k in p["effects"] for k in ("EFF_EVASION","EFF_REGENERATION","EFF_DAMAGE_SHIELD","EFF_PAIN_SUPPRESSION"))
    return (far and hp>=.92) or (covered and max(turns)<=4)


def frontiers(s,skipped,direction):
    rows=s["map"]["rows"]
    w,h=len(rows[0]),len(rows)
    p=s["player"]
    origin=p["x"],p["y"]
    seen={origin}
    blocked={(v["x"],v["y"]) for v in s["map"]["points"] if v["symbol"]=="!" or "sealed" in v["name"].lower()}
    if s["zone"]=="wilderness":blocked.update((v["x"],v["y"]) for v in s.get("visible",[]))
    q=deque([(origin,0)])
    candidates=[]
    while q:
        (x,y),dist=q.popleft()
        unknown=0
        for dx,dy in ((0,1),(0,-1),(-1,0),(1,0),(-1,-1),(1,1),(-1,1),(1,-1)):
            at=(x+dx,y+dy)
            a,b=at
            if at in seen or not (0<=a<w and 0<=b<h):continue
            if rows[b][a]==" ":
                unknown+=1
                continue
            seen.add(at)
            if rows[b][a] not in "#~" and at not in blocked:q.append((at,dist+1))
        if unknown and dist and (x,y) not in skipped:
            dx,dy=x-p["x"],y-p["y"]
            fav=(direction[0]*dx+direction[1]*dy)/max(1,dist)
            score=unknown*1.4-dist*.87+fav*5
            candidates.append((score,x,y))
    return candidates


def known_step(s,target):
    rows=s["map"]["rows"]
    p=s["player"]
    start=(p["x"],p["y"])
    avoid={(v["x"],v["y"]) for v in s["map"]["points"]
           if v["symbol"]=="!" or "sealed" in v["name"].lower()}
    avoid.update((v["x"],v["y"]) for v in s.get("visible",[]))
    air=p.get("resources",{}).get("air",{})
    swim=not air.get("suffocating") and (air.get("noBreath") or
         (air.get("water") and s["map"].get("waterOnly") and air.get("terrain",0)>=0))
    seen={start}
    queue=deque([(start,None)])
    while queue:
        (x,y),first=queue.popleft()
        for d in (2,4,6,8,1,3,7,9):
            nx,ny=x+(d-1)%3-1,y+1-(d-1)//3
            at=(nx,ny)
            if at in seen or at in avoid or not (0<=ny<len(rows) and 0<=nx<len(rows[ny])):continue
            seen.add(at)
            tile=rows[ny][nx]
            if tile in " #" or tile=="~" and not swim:continue
            if at==target:return first or d
            queue.append((at,first or d))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("action",choices=("follow","status","save"))
    ap.add_argument("--port",type=int,default=DEFAULT_PORT)
    ap.add_argument("--limit",type=int,default=20)
    args=ap.parse_args()
    folder,_=locate(args.batch)
    with exclusive(folder/"expedition.lock"):
        a=Expedition(folder,args.port)
        if args.action=="follow":a.follow(args.limit)
        elif args.action=="save":a.save()
        print(json.dumps(a.status(),ensure_ascii=False))


if __name__=="__main__":main()
