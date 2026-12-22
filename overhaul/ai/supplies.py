"""Player-visible supply actions. No map or unit database access."""
import re


def calm(state):
    return (state["phase"]=="ready" and state["reason"] not in ("paused","manual","projectile")
            and not any(v["hostile"] for v in state.get("visible",[])))


def treat(a,turns):
    """Explicit intervention only. Stop on the first adverse change."""
    if type(turns) is not int or not 0<=turns<=8:raise ValueError("Expected 0–8 turns")
    for remaining in range(turns,-1,-1):
        s=a.m.observe(True)
        p=s["player"]
        air=p["resources"].get("air",{})
        if (not calm(s) or air.get("suffocating") or air.get("terrain",0)<0
            or any(v["status"]=="detrimental" and k not in ("EFF_RUNE_COOLDOWN","EFF_INFUSION_COOLDOWN")
                   for k,v in p["effects"].items())):return False
        item=next((o for o in p["gear"] if o["location"]=="TOOL" and o.get("known")
                   and "totem of healing" in o["name"].lower()),None)
        if not item:return False
        if not re.search(r"\d+/\d+ cooldown",item["name"]):
            a.act("use",index=item["index"],inven=item["inven"],expect=item["name"],self=True)
            return a.state["player"]["hp"]>p["hp"]
        if not remaining:break
        a.act("wait")
        if a.state["player"]["hp"]<p["hp"]:return False
    return False


def supply(a):
    """Spend one natural gem, ready a larger stack, or rebuild a fallen golem."""
    cfg=a.policy.get("supplies",{}).get("alchemy")
    if not cfg or not calm(a.state):return False
    p=a.m.observe(True)["player"]
    if p["hp"]<p["maxhp"]*.92 or a.state["zone"]=="wilderness":return False
    skills={t["id"]:t for t in p["skills"] if not t.get("cooldown")}
    mana=p["resources"].get("mana",{}).get("current",0)
    count=p["resources"].get("gems",{}).get("current",0)
    dead=p.get("golem",{}).get("dead")
    minimum=max(15 if dead and cfg.get("refit") else 0,cfg.get("craftAt",0))
    if count<minimum:
        bag=[o for o in p["gear"] if o["location"]=="INVEN" and o.get("known") and not o["chest"]]
        stock=[o for o in bag if o.get("ammoGem") and o.get("count",0)>count]
        if stock:
            best=max(stock,key=lambda o:o["count"])
            a.act("wear",index=best["index"],expect=best["name"],inven=best["inven"])
            if a.state["player"]["resources"].get("gems",{}).get("current",0)<=count:
                raise RuntimeError("Alchemist gem reload interrupted")
            return True
        gems=[o for o in bag if o.get("carve") and 0<(o.get("tier") or 1)<=cfg.get("tier",1)]
        if gems and "T_CREATE_ALCHEMIST_GEMS" in skills and mana>=40:
            item=max(gems,key=lambda o:(o.get("count",1),-(o.get("cost") or 0)))
            a.act("carve",growth=True,index=item["index"],ref=item["carve"],expect=item["name"])
            return True
    if dead and cfg.get("refit") and "T_REFIT_GOLEM" in skills and mana>=15 and count>=15:
        a.act("skill",skill="T_REFIT_GOLEM",self=True,growth=True)
        if a.state.get("player",{}).get("golem",{}).get("dead"):
            a.state["reason"]="refit-interrupted"
        return True
    return False

def infusion_numbers(text):
    match=re.fullmatch(r"heal (\d+);\s*(?:cd (\d+)|(\d+) cd)",text.strip(),re.I)
    return (int(match[1]),int(match[2] or match[3])) if match else None


def inscription_offer(p,cfg):
    """A named slot or a strictly better equivalent. Never replace by list position."""
    skills=[t for t in p.get("skills",[]) if t["category"].startswith("inscriptions/")]
    if not p.get("inscriptionSlots") or len(skills)!=p["inscriptionSlots"]:return
    bag=[o for o in p["gear"] if o["location"]=="INVEN" and o.get("known") and not o["chest"]
         and o.get("ref") and o["type"]=="scroll"]
    for kind in cfg.get("upgrade",[]):
        if kind not in ("healing","regeneration"):continue
        current=[t for t in skills if t["id"].startswith("T_INFUSION:_"+kind.upper()+"_")]
        if len(current)!=1:continue
        old=infusion_numbers(current[0].get("inscription",""))
        if not old:continue
        offers=[]
        for item in bag:
            if item["subtype"]!="infusion" or not item["name"].lower().startswith(kind+" infusion"):continue
            match=re.search(r"\((heal [^()]+)\)$",item["name"],re.I)
            new=infusion_numbers(match[1]) if match else None
            if new and new[0]>=old[0]*cfg.get("ratio",1.1) and new[0]>old[0] and new[1]<=old[1]:
                offers.append((new[0],-new[1],item))
        if offers:
            value,cd,item=max(offers,key=lambda o:o[:2])
            return dict(item=item,talent=current[0]["id"],speaker=current[0]["name"],value=(value,-cd))
    extra=cfg.get("shatter")
    if not extra or not p["categoryPoints"] or p["level"]<extra["level"] or p["addedSlots"]>=extra["limit"]:return
    if extra.get("after") and not p["trees"].get(extra["after"],{}).get("known"):return
    key="T_RUNE:_SHATTER_AFFLICTIONS_"
    if any(t["id"].startswith(key) for t in skills):return
    offers=[]
    for item in bag:
        if item["subtype"]!="rune":continue
        match=re.fullmatch(r"shatter afflictions rune[^()]*\(absorb (\d+); cd (\d+)\)",item["name"],re.I)
        if match:offers.append((int(match[1]),-int(match[2]),item))
    if offers:
        _,_,item=max(offers,key=lambda o:o[:2])
        return dict(item=item,talent=key+str(p["inscriptionSlots"]+1),speaker="Rune: Shatter Afflictions",extra=True)


def inscribe(a):
    from ai import call
    from growth import safety
    cfg=a.policy.get("supplies",{}).get("inscriptions")
    if not cfg or not calm(a.state) or a.state["zone"]=="wilderness":return False
    g=call("growth-state",a.port)
    if safety(g) or g["rev"]!=a.state["rev"]:return False
    p=g["player"]
    # The Eidolon's plane keeps its zone-wide gravity status while resting.
    environmental={"EFF_ZERO_GRAVITY"} if g["zone"]=="eidolon-plane" else set()
    if any(e["status"]=="detrimental" and k not in environmental for k,e in p["effects"].items()):return False
    plan=inscription_offer(p,cfg)
    if not plan:return False
    o=plan["item"]
    a.act("inscribe",growth=True,index=o["index"],ref=o["ref"],expect=o["name"])
    d=a.state.get("dialog") or {}
    if (d.get("kind")!="mod.dialogs.Chat" or d.get("speaker")!=plan["speaker"]
            or "maximum number of inscriptions" not in d.get("text","")):
        raise RuntimeError("请核对原版铭文对话，未自动选择")
    answer="Buy a new slot with one talent category point." if plan.get("extra") else plan["speaker"]
    matches=[v for v in d["choices"] if re.sub(r"^[a-z]\)\s*","",v["text"])==answer]
    if len(matches)!=1:raise RuntimeError("没有唯一的铭文选项")
    a.act("choose",index=matches[0]["index"])
    if a.state["phase"]!="ready":raise RuntimeError("铭文结果待确认")
    result=call("growth-state",a.port)
    q=result["player"]
    skill=next((t for t in q["skills"] if t["id"]==plan["talent"]),None)
    cost=int(plan.get("extra",False))
    if (not skill or q["inscriptionSlots"]!=p["inscriptionSlots"]+cost or
            q["categoryPoints"]!=p["categoryPoints"]-cost or
            not cost and infusion_numbers(skill.get("inscription",""))!=plan["value"]):
        raise RuntimeError("铭文结果与预览不符，请检查")
    a.refresh_tools()
    if not safety(result):
        a.run("rest",limit=100)
    return True
