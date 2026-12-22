"""Closed set of candidate changes and paired acceptance rules for QA."""
from collections import defaultdict
from hashlib import sha256
from statistics import median
from battle import PLANS,preset,verify_plans
from checkpoints import HERE,locate,read

HEROES=("Archer","Berserker","Alchemist")
SLICES={"short":(1,32),"wide":(4,128),"long":(6,192)}
MOVES=("pace","finish","pursuit","heal","range")
BASE="stock"


def version():
    h=sha256()
    for p in sorted(HERE.rglob("*")):
        if p.suffix in (".lua",".json",".c",".inc") or p.name in (
            "ai.py","mission.py","database.py","battle.py","growth.py","tuning.py","hooks.py","build_ai.py",
            "verify_classes.py","nightshift.py"):
            h.update(p.relative_to(HERE).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def options(hero,name):
    if hero not in HEROES:raise ValueError("No candidate set for "+hero)
    battle=preset(hero)["battle"]
    plan=battle["plan"]
    for change in name.split("+"):
        if change==BASE:continue
        if change in SLICES:
            battle["sliceMs"],battle["burst"]=SLICES[change]
        elif change=="pace":
            if hero=="Berserker":plan["rest"]={"life":.94,"stamina":.72}
            elif hero=="Alchemist":plan["rest"]={"life":.96,"mana":.55}
        elif change=="pursuit":
            plan["pursue"]=min(10,plan.get("pursue",0)+3)
        elif change in MOVES:
            for rule in plan["rules"]:
                skill=rule.get("skill")
                if change=="heal" and skill=="@regeneration":
                    rule["when"]["hpBelow"]=.87
                    rule["recover"]=True
                elif change=="finish" and skill in ("T_SHOOT","T_CHANNEL_STAFF","T_STUNNING_BLOW_ASSAULT"):
                    rule["target"]="weakest"
                elif change=="range":
                    if skill=="@approach" and hero!="Berserker":rule["distance"]=5 if hero=="Archer" else 7
                    if skill=="T_WARSHOUT_BERSERKER":rule["when"]["foes"]=2
        else:raise ValueError("Unknown tuning variant")
    verify_plans({k:battle[k] for k in PLANS if k in battle},hero)
    return battle


def candidates(hero,ranking):
    base=options(hero,BASE)
    names=[name for name in (*SLICES,*MOVES) if options(hero,name)!=base]
    # Explore a combination of the best independently measured changes next.
    def best(names):
        entries=[(v["gain"],n) for n,v in ranking.items() if n in names and v["pairs"]>=4
                 and not v["failures"] and v["gain"]>0]
        return max(entries)[1] if entries else None
    a,b=best(SLICES),best(MOVES)
    if a and b:names.append(a+"+"+b)
    return names


def choose(hero,ranking):
    names=candidates(hero,ranking)
    def trial_cost(name):
        r=ranking.get(name,{})
        attempts=r.get("attempts",0)
        if attempts<3:return attempts
        # Give less time to unreliable or consistently slower variants.
        if r["failures"]>=2:return attempts*8
        if r["gain"]<0:return attempts*2
        return attempts/(1+min(.25,r["gain"])*4)
    return min(names,key=trial_cost)


def rank(pairs,revision,hero):
    groups=defaultdict(list)
    for pair in pairs:
        if pair["revision"]==revision and pair["hero"]==hero:
            groups[pair["variant"]].append(pair)
    ranks={}
    for name,rows in groups.items():
        good=[]
        failed=0
        for row in rows:
            a,b=row["stock"],row["trial"]
            if not b["complete"] or b.get("deaths",0) or b.get("selfHits",0):
                failed+=1
            elif a["complete"]:
                good.append((a,b))
        # Only the same saved first floor is eligible for comparisons.
        ratio=[1-b["seconds"]/a["seconds"] for a,b in good]
        gain=median(ratio) if good else 0
        wins=sum(v>0 for v in ratio)
        enough=len(good)>=7 and not failed and wins>=.75*len(good) and gain>=.03
        coverage=all(b["known"][1]>=a["known"][1]*.995 for a,b in good)
        kills=sum(b["kills"] for a,b in good)>=sum(a["kills"] for a,b in good)*.95
        health=sum(b["hp"] for a,b in good)>=sum(a["hp"] for a,b in good)*.95
        loot=sum(b["pickups"] for a,b in good)>=sum(a["pickups"] for a,b in good)*.90
        ranks[name]=dict(attempts=len(rows),pairs=len(good),wins=wins,gain=round(gain,5),failures=failed,
                         coverage=coverage,kills=kills,health=health,loot=loot,
                         accepted=enough and coverage and kills and health and loot)
    return ranks


def best_variant(stats):
    return max(((v["gain"],k) for k,v in stats.items() if v["accepted"]),default=(0,BASE))[1]


def selected(batch,hero):
    folder,_=locate(batch)
    data=read(folder/"ranking.json")
    if not data or data["revision"]!=version():raise ValueError("No tuning data for this build")
    name=best_variant(data["heroes"][hero])
    return name,options(hero,name)
