"""Public-only expedition commands. Never read the analysis database or the panel."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time
from ai import call, DEFAULT_PORT, HERE, valid_name
from battle import preset, PLANS

class Mission:
    # Installed only by the paired test runner on a disposable profile.
    batch_seed=None
    def __init__(self,port=DEFAULT_PORT,policy=None,policy_name=None):
        self.port=port
        self.state=self.observe()
        hero=self.state.get("player",{}).get("descriptor",{}).get("subclass","")
        self.policy=policy or preset(hero)
        self.policy_name=policy_name
        self.growth=[]
        self.growth_ticket=None
        # The host resolves the current profile's saved tactics at batch start.
        if not policy:
            for key in PLANS:self.policy.get("battle",{}).pop(key,None)
        self.seen=Counter()
        self.floors=[]

    def observe(self,detail=False):
        return call("inspect" if detail else "observe",self.port,map=True)

    def do(self,/,cmd,**k):
        if self.state.get("zone")=="wilderness":
            k.setdefault("patrol",self.policy.get("travel",{}).get("patrol","skip"))
        if self.batch_seed is not None and cmd in ("run","act","explore"):
            k["syncSeed"]=self.batch_seed()
        self.state=call("perform",self.port,rev=self.state["rev"],timeout=120,order=dict(cmd=cmd,**k))
        return self.state

    def act(self,/,verb,**k):return self.do("act",verb=verb,**k)

    def note(self,text,status="revisit"):
        return call("note",self.port,rev=self.state["rev"],status=status,note=text)

    def info(self):
        s=self.state
        p=s.get("player",{})
        # Reuse the last public terrain snapshot for path diagnostics. Include
        # no map payload in normal receipts, and never fetch an extra frame.
        nearby={}
        rows=s.get("map",{}).get("rows")
        if rows and s.get("reason") in ("tactics","combat-loop","path-obstructed","route-loop"):
            x,y=p.get("x"),p.get("y")
            if isinstance(x,int) and isinstance(y,int):
                left,top=max(0,x-11),max(0,y-11)
                nearby["terrain"]=dict(x=left,y=top,rows=[r[left:x+12] for r in rows[top:y+12]])
        return dict(zone=s.get("zone"),depth=s.get("depth"),reason=s.get("reason"),rev=s["rev"],
            level=p.get("level"),hp=p.get("hp"),x=p.get("x"),y=p.get("y"),actions=s["actions"],
            visible=[(v["name"],v.get("level"),v.get("hp"),v["x"],v["y"]) for v in s.get("visible",[])],
            boss=s.get("cost",{}).get("boss"),combat=s.get("cost",{}).get("combat"),
            floors=self.floors,dialog=s.get("dialog"),paths=self.points(),lines=s.get("lines",[])[-3:],
            **nearby,**({"growth":self.growth} if self.growth else {}))

    def points(self):
        return [(o["name"],o["x"],o["y"]) for o in self.state.get("map",{}).get("points",[])
                if o["symbol"] in (">","<","!") or o["symbol"]=="*" and o["name"] not in ("door","open door")]

    def walk(self,x,y):
        p=self.state["player"]
        if (p["x"],p["y"])!=(x,y):
            self.do("run",task="walk",x=x,y=y,limit=500)
        s=self.state
        return s["phase"]=="ready" and s["reason"] not in ("paused","manual") and (s["player"]["x"],s["player"]["y"])==(x,y)

    def descend(self):
        exits=[(x,y) for name,x,y in self.points() if name.lower() in
               ("next level","way to the next level","stairs down","way down")]
        if len(exits)!=1:return False
        # A moving companion can interrupt mouse navigation. Repath only
        # after real movement and while the player is free of hostiles.
        visited=set()
        for attempt in range(10):
            s=self.state
            pos=s["player"]["x"],s["player"]["y"]
            if pos in visited or s["phase"]!="ready" or any(v["hostile"] for v in s["visible"]):return False
            visited.add(pos)
            if self.walk(*exits[0]):break
            if self.state["reason"]!="arrived-or-interrupted":return False
        else:return False
        self.act("stairs")
        return True

    def upgrades(self):
        p=self.observe(True)["player"]
        if self.policy.get("subclass")!=p["descriptor"]["subclass"]:return False
        if not self.policy.get("level"):return False
        spec=self.policy["level"]
        for tree,n in spec.get("trees",{}).items():
            if p["categoryPoints"]>0 and p["level"]>=n and tree in p["trees"] and not p["trees"][tree]["known"]:
                self.act("level",trees=[tree])
                if self.state["phase"]!="ready":return True
                p=self.observe(True)["player"]
        available={id for t in p["trees"].values() if t["known"] for id in t["talents"]}
        ranks={s["id"]:s["rank"] for s in p["skills"]}
        skills=[]
        for tid,n in spec["talents"].items():
            if tid in available:skills.extend([tid]*max(0,n-ranks.get(tid,0)))
        if p["statPoints"] or (p["classPoints"] or p["genericPoints"]) and skills:
            self.act("level",stats=spec["stats"]*min(p["statPoints"],10),talents=skills)
        return True

    def inventory(self):
        return [o for o in self.observe(True)["player"]["gear"] if o.get("chest")]

    def gear_score(self,o):
        weights=self.policy.get("weights",{})
        return round(sum(val*weights.get(group+"."+key,0)
                         for group in ("combat","bonuses","resists","stats","damage")
                         for key,val in o.get(group,{}).items() if isinstance(val,(float,int))),2)

    def develop(self,deadline,review=False):
        remaining=int((deadline-time.perf_counter())*1000)
        if remaining<=0:
            self.state["reason"]="time-limit"
            return False
        before=self.state
        receipt=call("growth",self.port,op="review" if review else "apply",rev=before["rev"],policy=self.policy_name,
                     allocate=not review,equip=not review,since=self.growth_ticket,budgetMs=min(10000,remaining))
        self.growth_ticket=receipt.get("ticket")
        if not receipt.get("unchanged") or any(k in receipt for k in ("worn","allocated","stop")):
            self.growth.append(dict(depth=before["depth"],**receipt))
        elif self.growth:
            # Keep the last offer usable after the final floor check.
            self.growth[-1].update(ticket=self.growth_ticket,rev=receipt["rev"])
        if receipt["rev"]!=before["rev"]:self.state=self.observe()
        if receipt.get("overload"):self.state["overload"]=receipt["overload"]
        if receipt.get("stop") or time.perf_counter()>=deadline:
            self.state["reason"]=receipt.get("stop","time-limit")
            return False
        return True

    def clear(self,levels=1,allocate=False,seconds=10,develop=False):
        # Each local batch re-evaluates threats every turn. Here only handle
        # information popups, already explored exits and explicit level plans.
        initial=self.state
        started=time.perf_counter()
        begin=initial["actions"]
        zone,depth=initial["zone"],initial["depth"]
        upgraded=None
        reviewed_exit=False
        for _ in range(40):
            s=self.state
            if time.perf_counter()-started>=seconds:
                self.state["reason"]="time-limit"
                return
            if s.get("winner") or s["reason"] in ("manual","paused"):return
            if s["zone"]!=zone or not depth<=s["depth"]<depth+levels:return
            if s["phase"]=="dialog":
                d=s["dialog"]
                if d["kind"].split(".")[-1] in ("LorePopup","QuestPopup","UnlockDialog"):
                    self.act("key",key="EXIT")
                    continue
                allowed=self.policy.get("floors",{}).get(f'{s["zone"]}:{s["depth"]}',{})
                text=allowed.get(d.get("title"))
                button=next((b for b in d.get("buttons",[]) if b["text"]==text),None)
                if text and button and d["kind"]=="engine.ui.Dialog":
                    self.act("button",index=button["index"])
                    continue
                return
            if s["phase"]!="ready":return
            p=s["player"]
            pos=(s["depth"],p["x"],p["y"],s["reason"])
            self.seen[pos]+=1
            if self.seen[pos]>=3:
                self.note("Repeated position during auto-exploration at "+str(pos[1:3]))
                return
            if (allocate or develop) and not reviewed_exit and p["level"]!=upgraded and not any(v["hostile"] for v in s.get("visible",[])) and p["hp"]>=p["maxhp"]*.92:
                upgraded=p["level"]
                if develop:
                    if not self.develop(started+seconds):return
                    if self.state["rev"]!=s["rev"]:continue
                elif self.upgrades():continue
            options=dict(self.policy.get("battle",{}))
            remaining=int((seconds-(time.perf_counter()-started))*1000)
            if remaining<=0:
                self.state["reason"]="time-limit"
                return
            options["timeoutMs"]=min(remaining,options.get("timeoutMs",remaining))
            self.do("run",task="floor",limit=10000,**options)
            s=self.state
            if s["reason"] in ("paused","manual","winner"):return
            if s["phase"]=="dialog":continue
            if s["reason"]=="floor-clear":
                if develop and reviewed_exit:
                    if not self.develop(started+seconds,review=True):return
                elif develop:
                    reviewed_exit=True
                    if not self.develop(started+seconds):return
                    # Wearing armour takes game time. Confirm the floor is still clear.
                    if self.state["rev"]!=s["rev"]:continue
                elapsed=time.perf_counter()-started
                if elapsed>=seconds:
                    self.state["reason"]="time-limit"
                    return
                self.floors.append(dict(zone=zone,depth=s["depth"],seconds=round(elapsed,3),
                                        known=[initial["map"]["known"],s["map"]["known"]],
                                        actions=s["actions"]-begin,under10s=elapsed<10))
                if s["depth"]-depth+1>=levels or not self.descend():return
                started=time.perf_counter()
                initial=self.state
                begin=self.state["actions"]
                reviewed_exit=False
                if develop:upgraded=None
                continue
            if s["reason"] in ("boss","low-life","route-loop","combat-loop","path-obstructed"):
                self.note(s["reason"]+" "+str([(v["name"],v["x"],v["y"]) for v in s["visible"] if v["hostile"]]))
            return

def config(name):
    if name:return json.loads((HERE/"policies"/(valid_name(name)+".json")).read_text("utf8"))
    return {}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd",choices=["status","clear","chest","next","level","walk","fight","recall"])
    ap.add_argument("coords",nargs="*",type=int)
    ap.add_argument("--levels",default=1,type=int)
    ap.add_argument("--seconds",type=float,default=10,help="Wall-clock budget per floor")
    strategy=ap.add_mutually_exclusive_group()
    strategy.add_argument("--policy")
    strategy.add_argument("--tuned",metavar="BATCH",help="Use the validated results of a local QA batch")
    ap.add_argument("--allocate",action="store_true")
    ap.add_argument("--develop",action="store_true",help="Apply the class level plan and automatic gear upgrades during clear")
    ap.add_argument("--defer-vaults",action="store_true",help="Leave optional vault doors for a later visit")
    ap.add_argument("--focus")
    ap.add_argument("--steps",type=int,help="Optional explicit combat action limit")
    ap.add_argument("--port",type=int,default=DEFAULT_PORT)
    a=ap.parse_args()
    if a.develop and a.cmd!="clear":ap.error("--develop applies to clear")
    m=Mission(a.port,config(a.policy),a.policy)
    if a.tuned:
        from tuning import selected
        if a.cmd not in ("clear","fight"):ap.error("--tuned applies to clear or fight")
        hero=m.state["player"]["descriptor"]["subclass"]
        variant,m.policy["battle"]=selected(a.tuned,hero)
    if a.policy and m.policy.get("subclass")!=m.state["player"]["descriptor"]["subclass"]:
        raise ValueError("Policy and subclass must match")
    if a.cmd=="clear":
        if not .01<=a.seconds<=3600:ap.error("Invalid seconds")
        if a.defer_vaults:m.policy.setdefault("battle",{})["deferVaults"]=True
        m.clear(a.levels,a.allocate,a.seconds,a.develop)
    if a.cmd=="walk":m.walk(*a.coords)
    if a.cmd=="next":m.descend()
    if a.cmd=="level":m.upgrades()
    if a.cmd=="fight":
        battle=dict(m.policy.get("battle",{}))
        if a.steps is not None:
            if a.steps<1:raise ValueError("--steps must be positive")
            battle.update(boss=True,bossSteps=a.steps,limit=a.steps)
        m.do("run",task="fight",focus=a.focus or "",**battle)
    if a.cmd=="recall":
        rod=next(o for o in m.observe(True)["player"]["gear"] if o["name"].startswith("Rod of Recall (1/1)"))
        m.act("use",index=rod["index"],inven=rod["inven"],expect=rod["name"])
        if m.state["phase"]=="ready" and not m.state["visible"]:
            m.do("run",task="wait",limit=41,stopEnemy=True)
    if a.cmd=="chest":
        print(json.dumps([(o["index"],o["name"],m.gear_score(o)) for o in m.inventory()],ensure_ascii=False))
    else:
        info=m.info()
        if a.tuned:info["variant"]=variant
        print(json.dumps(info,ensure_ascii=False))

if __name__=="__main__":
    try:main()
    except (RuntimeError,KeyError,ValueError,OSError) as e:sys.exit(str(e))

