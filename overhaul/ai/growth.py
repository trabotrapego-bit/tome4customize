"""Local, public-only planning for level points and equipment. No database reads."""
from collections import OrderedDict
import json
import math
import re
import secrets
import threading
import time
from battle import FOLDER, preset

POINTS=("statPoints","classPoints","genericPoints","categoryPoints")
SAFE_SLOTS=("HEAD","CLOAK","BODY","HANDS","FEET","BELT","NECK")
WEIGHTS={"bonuses.max_life":.3,"bonuses.combat_def":2,"bonuses.combat_armor":2,
         "bonuses.combat_mentalresist":.4,"bonuses.combat_physresist":.4,"bonuses.combat_spellresist":.4,
         "bonuses.combat_spellpower":1.5,"bonuses.combat_dam":1.5,"bonuses.fatigue":-.5,
         "bonuses.combat_atk":1,"bonuses.life_regen":2,"combat.dam":3,"combat.apr":1,
         "combat.physcrit":1,"resists.all":4,"resists.*":.6,"stats.*":1,"damage.*":.5}
GROUPS=("combat","bonuses","resists","stats","damage","mastery")


def flat(o):
    return {group+"."+k:v for group in GROUPS for k,v in o.get(group,{}).items()
            if type(v) in (float,int) and v}


def score(attrs,weights):
    return round(sum(v*weights.get(k,weights.get(k.split(".")[0]+".*",0)) for k,v in attrs.items()),2)


def points(p):
    return {k:p.get(k,0) for k in POINTS}


def ranks(p):
    return {s["id"]:s["rank"] for s in p.get("skills",[])}


def level_orders(p,spec):
    if not spec:return {}
    trees=p["trees"]
    for name,n in spec.get("trees",{}).items():
        if p["categoryPoints"] and p["level"]>=n and name in trees and not trees[name]["known"]:
            return {"trees":[name]}
    known={tid for tree in trees.values() if tree["known"] for tid in tree["talents"]}
    levels=ranks(p)
    skills=[]
    if p["classPoints"] or p["genericPoints"]:
        for tid,n in spec.get("talents",{}).items():
            if not p["genericPoints" if tid in p.get("generic",{}) else "classPoints"]:continue
            if tid in known:skills.extend([tid]*max(0,n-levels.get(tid,0)))
    stats=[]
    # Milestones use current displayed attributes. Costs and caps still go
    # through the game's level-up dialog. Never reserve points indefinitely.
    for rule in spec.get("milestones",[]):
        if p["level"]<rule.get("level",1):continue
        if rule.get("loadAt") and p.get("load",0)<rule["loadAt"]*p.get("maxLoad",1):continue
        key=rule["stat"]
        if key not in p.get("stats",{}):continue
        gap=max(0,rule["to"]-int(p["stats"][key])-stats.count(key))
        stats.extend([key]*min(gap,p["statPoints"]))
    stats.extend(spec.get("stats",[])*min(p["statPoints"],10))
    # Spending stats or learning a prerequisite can unlock a later talent in
    # this same dialog. Only skip it if no first step can succeed.
    if not stats and "learnable" in p and not any(tid in p["learnable"] for tid in skills):return {}
    return {k:v for k,v in (("stats",stats),("talents",skills)) if v}


def progress(a,b):
    old=ranks(a)
    return dict(stats={k:v-a["stats"].get(k,0) for k,v in b["stats"].items() if v!=a["stats"].get(k,0)},
                skills={tid:v-old.get(tid,0) for tid,v in ranks(b).items() if v!=old.get(tid,0)},
                trees=[k for k,t in b["trees"].items() if t["known"] and not a["trees"].get(k,{}).get("known")])


def offers(p,policy):
    cfg=policy.get("growth",{})
    slots=set(cfg.get("slots",SAFE_SLOTS)) & set(SAFE_SLOTS)
    weights={**WEIGHTS,**policy.get("weights",{})}
    bag=[o for o in p["gear"] if o["location"]=="INVEN"]
    worn={o["location"]:o for o in p["gear"] if o["worn"]}
    fingers=sum(1 for o in p["gear"] if o["worn"] and o["location"]=="FINGER")
    rows=[]
    for o in bag:
        slot=o.get("slot")
        if not slot or not o["known"]:continue
        free=slot=="FINGER" and o.get("capacity",0)>max(1,fingers)
        old={} if free else worn.get(slot,{})
        a,b=flat(old),flat(o)
        change={k:round(b.get(k,0)-a.get(k,0),3) for k in sorted(a.keys()|b.keys()) if a.get(k,0)!=b.get(k,0)}
        gain=score(change,weights)
        reason=None
        if not o["wearable"]:reason=o.get("blocked") or "requirements"
        elif (old.get("breath",{}).get("water",0)>0 or old.get("bonuses",{}).get("no_breath",0)>0) and not (
                o.get("breath",{}).get("water",0)>0 or o.get("bonuses",{}).get("no_breath",0)>0):
            reason="breathing"
        elif free:reason="free-ring"
        elif o.get("capacity")!=1:reason="multi-slot"
        elif slot not in slots:reason="manual-slot"
        elif not policy:reason="unconfigured"
        elif old and (not old.get("known") or old.get("subtype")!=o["subtype"]):reason="different-type"
        elif any(v.get("special") or v.get("quality") not in ("normal","ego") and not (
                not old and v.get("quality")=="rare" and v.get("type")=="armor"
                and slot in cfg.get("fillRareSlots",())) for v in (o,old) if v):
            reason="special"
        elif gain<cfg.get("minGain",2):reason="small-gain"
        elif any(v<0 and k!="bonuses.fatigue" for k,v in change.items()):reason="tradeoff"
        elif change.get("bonuses.fatigue",0)>cfg.get("maxFatigueIncrease",3):reason="fatigue"
        elif old and not a:reason="unscored-current"
        elif any(k.startswith("bonuses.") and k not in weights for k in a.keys()|b.keys()):
            reason="unscored-effect"
        row=dict(ref=o["ref"],slot=slot,name=o["name"],replaces=old.get("name"),replace=old.get("ref",0),
                 quality=o.get("quality"),gain=gain,delta=change,auto=reason is None,
                 wearable=bool(o["wearable"] and (o.get("capacity")==1 or free)))
        if free:row["position"]=fingers+1
        if slot in ("MAINHAND","OFFHAND","QUIVER") and (not old or o.get("subtype")!=old.get("subtype")):
            row["reason"]="different-loadout"
            row["gain"]=None
            row["auto"]=False
            reason=None
        if reason:row["reason"]=reason
        if o["chest"]:row["chest"]=True
        if row["wearable"] and p.get("loadDetail"):
            row["forecast"]=load_forecast(p,row,old,o,policy.get("growth",{}).get("recycleReplaced",True))
        rows.append(row)
    rows.sort(key=lambda r:(not r["auto"],not r["wearable"],-(r["gain"] or 0),r["ref"]))
    return rows


def retirement(p,row):
    """Match both physical objects after the original equip action sorted the bag."""
    old=next((o for o in p["gear"] if o.get("ref")==row["replace"] and not o["worn"]
              and o.get("location")=="INVEN" and o.get("retire")==row["replace"]),None)
    new=next((o for o in p["gear"] if o.get("ref")==row["ref"] and o["worn"] and o["location"]==row["slot"]),None)
    if not old or not new or not row["replace"] or old["name"]!=row["replaces"] or new["name"]!=row["name"]:return
    if (old.get("special") or not old.get("known") or not new.get("known") or old.get("chest") or
        old.get("quality") not in ("normal","ego") or old.get("subtype")!=new.get("subtype") or
        old.get("slot")!=row["slot"] or any(o.get("breath") or o.get("bonuses",{}).get("no_breath") for o in (old,new)) or
        old.get("capacity")!=1 or new.get("capacity")!=1 or old.get("type")!=new.get("type")):return
    a,b=flat(old),flat(new)
    if row["slot"]=="QUIVER":
        # Never spend a spare for a temporary difference in loaded rounds.
        prev,curr=old.get("combat",{}),new.get("combat",{})
        family={"arrow":"bow","shot":"sling"}.get(old.get("subtype"))
        if (not family or old.get("type")!="ammo" or old["quality"]!="normal" or old.get("affixes")
            or any(c.get("talented")!=family or not c.get("dam") or not c.get("capacity") for c in (prev,curr))
            or prev.get("accuracy_effect")!=curr.get("accuracy_effect")
            or curr.get("shots_left",0)<prev["capacity"]):return
        a.pop("combat.shots_left",None)
        b.pop("combat.shots_left",None)
    elif old.get("type") not in ("weapon","armor") or row["slot"] not in (*SAFE_SLOTS,"MAINHAND","OFFHAND"):return
    if not a and old["quality"]!="normal":return
    better=False
    for key in a.keys()|b.keys():
        delta=b.get(key,0)-a.get(key,0)
        if key in ("bonuses.fatigue","combat.physspeed","bonuses.die_at"):delta=-delta
        if delta<0:return
        if delta>0:better=True
    if better:return old


def load_forecast(p,row,old,item,recycle):
    # ToME counts every slot except pending chest items. A regular bag swap
    # has zero gross mass change. The old item was counted while equipped.
    total=sum(p["loadDetail"].get(k,0) for k in ("worn","swap","pack"))
    gross=total+(0 if item.get("counted",not item.get("chest")) else item["weight"])
    def weight(x):return math.floor(round(x,7))
    def strength(x):return x.get("stats",{}).get("1",0)
    def limit(x):return x.get("bonuses",{}).get("max_encumber",0)
    strength_after=max(p["minStr"],p["rawStr"]+strength(item)-strength(old))
    capacity=weight(70+1.8*strength_after+p["capacityBonus"]+limit(item)-limit(old))
    can_retire=False
    if old and old.get("canRetire"):
        displaced=dict(old,location="INVEN",worn=False,retire=old["ref"])
        equipped=dict(item,location=row["slot"],worn=True,chest=False)
        can_retire=bool(retirement(dict(gear=[displaced,equipped]),row))
    kept=weight(gross)
    released=weight(gross-old["weight"]) if can_retire else None
    after=released if recycle and can_retire else kept
    return dict(before=p["load"],beforeMax=p["maxLoad"],keep=kept,retire=released,load=after,
                maxLoad=capacity,overBy=max(0,after-capacity))


def fitting_rows(p,policy,ref):
    gear={o["ref"]:o for o in p["gear"] if "ref" in o}
    for row in offers(p,policy):
        if ref is not True and ref!=row["ref"]:continue
        if row["wearable"]:
            yield row
            continue
        item=gear[row["ref"]]
        count=item.get("capacity",0)
        if not item.get("wearable") or count<=1:continue
        worn={o["index"]:o for o in p["gear"] if o["worn"] and o["location"]==row["slot"]}
        for i in ([len(worn)+1] if len(worn)<count else range(1,count+1)):
            old=worn.get(i,{})
            if old and not old.get("known"):continue
            a,b=flat(old),flat(item)
            delta={k:round(b.get(k,0)-a.get(k,0),3) for k in sorted(a.keys()|b.keys()) if a.get(k,0)!=b.get(k,0)}
            yield dict(row,position=i,replace=old.get("ref",0),replaces=old.get("name"),delta=delta)


def prediction(p,row,recycle,fit):
    item=next(o for o in p["gear"] if o["ref"]==row["ref"])
    old=next((o for o in p["gear"] if o["ref"]==row["replace"]),{})
    w=load_forecast(p,row,old,item,recycle)
    key=str(row["ref"])+(":"+str(row["position"]) if "position" in row else "")
    detail=fit.get(key,{})
    if "maxLoad" in detail:
        w["maxLoad"]=detail["maxLoad"]
        w["overBy"]=max(0,w["load"]-w["maxLoad"])
    changes={k:[round(n,4) if type(n)==float else n for n in pair]
             for k,pair in detail.get("changes",{}).items()}
    if not detail or detail.get("unavailable"):
        # A script-specific projection may be unavailable. Equipment deltas
        # remain useful but must never be presented as resulting actor values.
        changes={"delta."+k:[0,v] for k,v in row["delta"].items()}
    result=dict(ref=row["ref"],name=row["name"],slot=row["slot"],replaces=row["replaces"],
                forecast=w,changes=changes)
    if "position" in row:result.update(position=row["position"],replace=row["replace"])
    if detail.get("conditional"):result["conditional"]=sorted(detail["conditional"])
    if not detail or detail.get("unavailable"):result["partial"]=True
    return result


def compact_fitting(view):
    # Factor out identical changes from every alternative for the same slot.
    # Each ring can replace a different item, so it keeps an independent diff.
    shared={}
    for slot in {o["slot"] for o in view["items"]}:
        group=[o for o in view["items"] if o["slot"]==slot]
        if len(group)<2 or any("position" in o or o.get("partial") for o in group):continue
        same={k:v for k,v in group[0]["changes"].items() if all(o["changes"].get(k)==v for o in group[1:])}
        if not same:continue
        shared[slot]=dict(replaces=group[0]["replaces"],changes=same)
        for o in group:
            del o["replaces"]
            for k in same:del o["changes"][k]
    if shared:view["shared"]=shared
    # Unique values are shorter as [from,to] pairs. Repeated player stats
    # share their initial value. Item modifiers always refer to their own slot.
    values={}
    for item in view["items"]:
        for k,(x,y) in item["changes"].items():
            if not k.startswith(("item.","delta.")):values.setdefault(k,[]).append(x)
    base={k:v[0] for k,v in values.items() if len(v)>1 and len(set(v))==1}
    for item in view["items"]:
        after={}
        local={}
        for k,(x,y) in item.pop("changes").items():
            if k in base:after[k]=y
            else:local[k]=[x,y]
        if local:item["changes"]=local
        if after:item["after"]=after
        f=item.pop("forecast")
        item["load"]=[f["load"],f["maxLoad"]]
        if f["retire"] is not None:item.update(keep=f["keep"],retire=f["retire"])
        if f["overBy"]:item["overBy"]=f["overBy"]
    view["before"]=base
    return view


def safety(s):
    if s["phase"]!="ready":return s["phase"]
    p=s["player"]
    if s["reason"] in ("paused","manual","time-limit"):return s["reason"]
    if s["unsafe"] and s.get("obstruction")=="projectile":return "projectile"
    if s["unsafe"] or p["hp"]<p["maxhp"]*.92:return "unsafe"


def shortlist(rows,full):
    if full:return rows
    out=[]
    seen=set()
    for row in rows:
        key=(row["slot"],row["auto"])
        rare=row["quality"] in ("unique","rare","randart")
        if rare or key not in seen and row["wearable"] and (row["auto"] or (row["gain"] or 0)>0 or row.get("reason")=="special"):
            out.append(row)
            seen.add(key)
    return out


class Growth:
    def __init__(self):
        self.lock=threading.Lock()
        self.reviews=OrderedDict()

    def run(self,host,c):
        with self.lock:
            return self._run(host,c)

    def simulate(self,host,c):
        ref=c.get("ref",True)
        if "ref" in c and (type(ref)!=int or ref<1):raise ValueError("Expected a positive equipment reference")
        for key in ("recycleReplaced","compact","overweightOnly"):
            if type(c.get(key,False))!=bool:raise ValueError(key+" must be boolean")
        with self.lock:
            s=host.control(dict(cmd="growth-state",fit=ref))
            if s["rev"]!=c.get("rev",s["rev"]):raise ValueError("stale state")
            if s["phase"]!="ready":raise ValueError("Wait for a decision point")
            p=s["player"]
            policy=preset(p["descriptor"]["subclass"])
            recycle=c.get("recycleReplaced",policy.get("growth",{}).get("recycleReplaced",True))
            items=[prediction(p,r,recycle,s.get("fit",{})) for r in fitting_rows(p,policy,ref)]
            if ref is not True and not items:raise ValueError("Select an identified, wearable item")
            view=dict(rev=s["rev"],spentActions=0,load=p["load"],maxLoad=p["maxLoad"],
                      loadDetail=p["loadDetail"],recycleReplaced=recycle,items=items)
            if c.get("overweightOnly"):
                view["checked"]=len(items)
                view["items"]=[o for o in items if o["forecast"]["overBy"]]
            return compact_fitting(view) if c.get("compact") else view

    def _run(self,host,c):
        op=c.get("op","review")
        if op not in ("review","apply"):raise ValueError("Use op=review or op=apply")
        if set(c)-{"cmd","rev","op","allocate","equip","wear","ticket","since","full","budgetMs","policy","recycleReplaced"}:
            raise ValueError("Unknown growth option")
        for key in ("allocate","equip","full","recycleReplaced"):
            if type(c.get(key,False))!=bool:raise ValueError(key+" must be boolean")
        chosen=c.get("wear",[])
        if not isinstance(chosen,list) or len(chosen)>12 or any(type(v)!=int for v in chosen):
            raise ValueError("wear requires at most 12 item references")
        if op=="review" and (chosen or c.get("allocate") or c.get("equip")):
            raise ValueError("Use op=apply for changes")
        if op=="apply" and not (chosen or c.get("allocate") or c.get("equip")):
            raise ValueError("Specify allocate=true, equip=true or wear=[...]")
        if chosen and (not c.get("ticket") or c.get("equip")):
            raise ValueError("Select items with the review ticket, without equip=true")
        ms=c.get("budgetMs",10000)
        if type(ms)!=int or not 1<=ms<=10000:raise ValueError("Invalid growth time limit")
        until=time.perf_counter()+ms/1000
        with host.cv:
            if host.closed or host.error or host.db.fault:raise ValueError("Game or recorder unavailable")
            state=host.state
            hero=state.get("player",{}).get("descriptor",{}).get("subclass")
        if not hero:raise ValueError("Enter the game first")
        policy=preset(hero)
        if c.get("policy"):
            if not re.fullmatch("[A-Za-z0-9_-]{2,40}",c["policy"]):raise ValueError("Invalid policy name")
            policy=json.loads((FOLDER/(c["policy"]+".json")).read_text("utf8"))
            if policy.get("subclass")!=hero:raise ValueError("Policy does not match character")
        old=self.reviews.get(c.get("since"))
        # Only reuse read-only replies. Every mutation starts with a fresh
        # inventory, then checks the state version and item references in Lua.
        if op=="review" and old and not c.get("ticket") and state["phase"]=="ready" and (
            old["rev"]==state["rev"]==c.get("rev",state["rev"]) and old["hero"]==hero
            and old["policy"]==policy and old["full"]==bool(c.get("full")) and not old["stop"]
        ):
            return dict(rev=state["rev"],hero=hero,phase="ready",ticket=c["since"],spentActions=0,unchanged=True)
        def read():return host.control({"cmd":"growth-state"})
        s=read()
        if c.get("rev",s["rev"])!=s["rev"]:raise ValueError("stale state")
        if "player" not in s or s["player"]["descriptor"]["subclass"]!=hero:raise ValueError("Not ready for growth")
        current=offers(s["player"],policy)
        if "ticket" in c:
            prev=self.reviews.get(c["ticket"])
            if not prev or prev["rev"]!=s["rev"] or prev["hero"]!=hero or prev["items"]!=current or prev["policy"]!=policy:
                raise ValueError("stale growth ticket")
            if set(chosen)-set(prev["shown"]):raise ValueError("Item not in review")
        if chosen:
            targets=[r for r in current if r["ref"] in chosen and r["wearable"]]
            if len({r["slot"] for r in targets})!=len(chosen):raise ValueError("Invalid or conflicting equipment")
        before=s["player"]
        actions=s["actions"]
        worn=[]
        stopped=safety(s)
        upgraded={}
        alert=None

        def act(verb,**args):
            nonlocal s,stopped
            if time.perf_counter()>=until:
                stopped="time-limit"
                return False
            reply=host.control(dict(cmd="act",verb=verb,rev=s["rev"],growth=True,**args))
            done=host.control(dict(cmd="wait",rev=reply["rev"],timeout=max(0,until-time.perf_counter())))
            if not done["done"] or done.get("fault"):
                host.control(dict(cmd="pause"))
                stopped=done.get("fault") or "time-limit"
            s=host.control(dict(cmd="growth-state",fit="sheet")) if verb=="wear" else read()
            stopped=stopped or safety(s)
            if not stopped and s["reason"]!="action":stopped=s["reason"]
            return not stopped

        if op=="apply" and c.get("allocate") and not stopped:
            spec=policy.get("level")
            while spec and not stopped:
                order=level_orders(s["player"],spec)
                if not order:break
                if not act("level",**order):break
                if not order.get("trees") or not s["player"]["trees"][order["trees"][0]]["known"]:break
            if "player" in s:upgraded=progress(before,s["player"])

        if op=="apply" and not stopped and (chosen or c.get("equip")):
            recycle=c.get("recycleReplaced",policy.get("growth",{}).get("recycleReplaced",True))
            limit=min(12,int(policy.get("growth",{}).get("maxWear",6)))
            used=set()
            for i in range(len(chosen) if chosen else limit):
                rows=offers(s["player"],policy)
                if chosen:
                    row=next((r for r in rows if r["ref"]==chosen[i] and r["wearable"]),None)
                    original=next(r for r in current if r["ref"]==chosen[i])
                    if (not row or row["replace"]!=original["replace"] or row["name"]!=original["name"]
                            or row.get("position")!=original.get("position")):
                        stopped="equipment-changed"
                        break
                else:
                    eligible=[r for r in rows if r["auto"] and r["slot"] not in used]
                    row=min(eligible,key=lambda r:r.get("forecast",{}).get("overBy",0),default=None)
                    if not row:break
                item=next(o for o in s["player"]["gear"] if o["ref"]==row["ref"])
                fit=host.control(dict(cmd="growth-state",fit=row["ref"]))
                if fit["rev"]!=s["rev"]:raise ValueError("stale state")
                if safety(fit):
                    stopped=safety(fit)
                    break
                plan=prediction(fit["player"],row,recycle,fit.get("fit",{}))
                if plan["forecast"]["overBy"]:
                    stopped="predicted-overload"
                    alert=plan
                    break
                used.add(row["slot"])
                act("wear",index=item["index"],inven=item["inven"],expect=item["name"],
                    ref=row["ref"],replace=row["replace"],position=row.get("position",1))
                if not any(o.get("ref")==row["ref"] and o["worn"] and o["location"]==row["slot"]
                           and ("position" not in row or o["index"]==row["position"])
                           for o in s.get("player",{}).get("gear",[])):
                    stopped=stopped or "wear-failed"
                else:
                    receipt=dict(slot=row["slot"],name=row["name"],replaced=row["replaces"],forecast=plan["forecast"],
                                 actual=[s["player"]["load"],s["player"]["maxLoad"]],changes=plan["changes"])
                    for key in ("partial","conditional","position"):
                        if key in plan:receipt[key]=plan[key]
                    sheet=s.get("sheet",{})
                    mismatch={k:[pair[1],round(sheet[k],4)] for k,pair in plan["changes"].items()
                              if k in sheet and abs(sheet[k]-pair[1])>.001}
                    if mismatch:receipt["deviations"]=mismatch
                    worn.append(receipt)
                    if stopped and receipt["actual"][0]>receipt["actual"][1]:alert=dict(plan,actual=receipt["actual"])
                if stopped:break
                removed=retirement(s["player"],row) if recycle and row.get("replace") else None
                if removed:
                    before_load=s["player"]["load"]
                    before_gold=s["player"]["gold"]
                    act("retire",index=removed["index"],ref=removed["ref"],slot=row["slot"],
                        replacement=row["ref"],expect=removed["name"])
                    if not stopped and any(o.get("ref")==removed["ref"] for o in s["player"]["gear"]):
                        stopped="recycle-failed"
                    if not stopped:
                        worn[-1].update(recycled=removed["name"],loadFreed=before_load-s["player"]["load"],
                                        gold=round(s["player"]["gold"]-before_gold,2))
                    if stopped:break
                actual=s["player"]
                receipt["actual"]=[actual["load"],actual["maxLoad"]]
                if actual["load"]>actual["maxLoad"]:
                    alert=dict(plan,actual=receipt["actual"])
                    stopped="encumbered"
                    break
        result=dict(rev=s["rev"],hero=hero,phase=s["phase"],spentActions=s["actions"]-actions)
        if alert:result["overload"]=alert
        if stopped:result["stop"]=stopped
        if s.get("dialog"):result["dialog"]=s["dialog"]
        if upgraded and any(upgraded.values()):result["allocated"]=upgraded
        if worn:result["worn"]=worn
        if "player" not in s:return result
        p=s["player"]
        rows=offers(p,policy) if op=="apply" else current
        shown=shortlist(rows,c.get("full"))
        order=level_orders(p,policy.get("level"))
        info=dict(level=p["level"],points=points(p),equipment=len(rows),candidates=shown)
        if order:
            info["next"]={k:v[:min(8,p["statPoints"])] if k=="stats" else list(dict.fromkeys(v))[:8] for k,v in order.items()}
        ticket="g"+secrets.token_hex(6)
        record=dict(rev=s["rev"],hero=hero,items=rows,shown={r["ref"]:r for r in shown},summary=info,
                    full=bool(c.get("full")),policy=policy,stop=stopped)
        self.reviews[ticket]=record
        if len(self.reviews)>32:self.reviews.popitem(last=False)
        result["ticket"]=ticket
        if old and old["hero"]==hero:
            if old["summary"]==info:
                result["unchanged"]=True
            else:
                result.update({k:v for k,v in info.items() if k!="candidates" and old["summary"].get(k)!=v})
                result["candidates"]=[r for r in shown if old["shown"].get(r["ref"])!=r]
                result["removed"]=sorted(old["shown"].keys()-record["shown"].keys())
                if "next" in old["summary"] and "next" not in info:result["next"]={}
        else:result.update(info)
        return result
