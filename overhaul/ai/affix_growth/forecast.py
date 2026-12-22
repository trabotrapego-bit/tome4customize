"""PoE2-v2 damage for stratified, actual in-engine equipment rolls. Python 3.13 + NumPy."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import math
import numpy as np

from budget import DEST, LEVELS, SLOTS, plan, read_budget

SEED = 21122026
STAGES = ("巨魔沼泽", "迷宫", "恐惧王座", "瑞库纳", "四傲慢", "高峰")
TARGET = (32, 75, 151, 219, 349, 597)
HP = dict(Iris=(109.5, 177.1, 371.8, 481., 828.7, 1656.2),
          Rowan=(104, 173, 358, 470, 859, 1523))
# Raw ranks in the last Iris player profile <= each benchmark level, before the final bosses.
# Lightning, Manathrust, Chain Lightning, Shock, Tempest (on), Keen Senses (on).
RANKS = ((4,2,0,0,0,0), (5,4,1,0,0,0), (5,5,4,1,0,1)) + ((5,5,4,1,5,5),)*3
TRAINING = (1,3,4,5,5,5)
TYPES = "PHYSICAL FIRE COLD LIGHTNING ACID NATURE BLIGHT LIGHT DARKNESS ARCANE TEMPORAL MIND".split()
CORE = {"longbow", "arrow", "staff", "neck", "ring", "ring2"}
FOCUS = CORE | {"body", "hands"}
MAGE = ["staff","body","head","hands","ring","ring2","neck","cloak","feet","belt","lite","tool"]
MAGE_FIELDS = 14  # Two damage multipliers and a level bonus, separate from elemental INC.
BOW = ["arrow","longbow"] + MAGE[1:]


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f]
    assert rows[-1] == ["DONE"]
    return rows


def write(name, fields, rows):
    with (DEST/name).open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(fields)
        out.writerows(rows)


def params(s):
    return {x.split("=")[0]:float(x.split("=")[1]) for x in s.split(",") if x}


def talent(level, base, high):
    ref = np.where(level<=1.3, 20+10*level/1.3,
                   np.where(level<=3.9, 30+11*(level-1.3), 58.6+8*(level-3.9)))
    return (high * (base+ref)/(base+100) * (.2+.8*np.sqrt(level))/(.2+.8*math.sqrt(5)))**1.04


def tempest(level):
    return 2.5+7.5*(np.sqrt(level)-1)/(math.sqrt(5)-1)


def weapon(dam, tl, span):
    weight = np.maximum(0, np.minimum((dam-14)/10, (60-dam)/36))
    return dam*1.3234*(1+.09*weight)*(1+np.sqrt(tl/5)/1.5)*(1+np.maximum(1,span))/2


def rotation(tl):
    return 1+.8*np.sqrt(tl/5)/3


def verify(rows):
    checks = [r for r in rows if r[0]=="check"]
    assert len(checks)==6
    for i,r in enumerate(checks):
        tl,bow,lightning,chain,thrust,shock,storm,keen = map(float,r[2:])
        base = weapon((14,21,32,36,44,54)[i], tl, 1.4)
        avg = (base+(0,0,8,15,25,40)[i])*(1+(0,10,20,35,65,115)[i]/100)
        avg *= .9*(1+.9*(5,10,12,15,20,25)[i]/100)*rotation(tl)
        assert round(bow)==TARGET[i]
        np.testing.assert_allclose(
            [avg, talent(tl,20,350)*2/3*1.31*1.345, talent(tl,28,330), talent(tl,20,230),
             talent(tl,25,280),tempest(tl),talent(tl,2,12)],
            [bow,lightning,chain,thrust,shock,storm,keen], rtol=1e-11)


def anchor():
    comparison=[]
    with (DEST/"iris.csv").open(encoding="utf8") as f:
        for i,r in enumerate(csv.reader(f)):
            if not i:
                continue
            event,level,worn,light,arc,crit,power,*ranks = map(int,r)
            assert tuple(ranks)==RANKS[i-1]
            results=spell(np.array([light,arc,crit,power]+[0]*(MAGE_FIELDS-4)),i-1,True)
            comparison.append([event,level,LEVELS[i-1],results["turn"],results["bolt"]])
    assert len(comparison)==len(LEVELS)
    write("anchor.csv",["event","actual_level","stage_level","turn","bolt"],comparison)


def features(r, mage):
    # Include only the properties used by the matching attack path.
    tag,key,base,name,egos,anti,kind,s = r
    group = key[1:-2] if tag=="item" else key.split("/")[0]
    arrow = group in ("arrow","ammo")
    bow = group in ("longbow","bow")
    p = defaultdict(float, params(s))
    cp = p["combat_critical_power"]
    cc = p["combat_generic_crit"]
    if mage:
        return [p["i.all"]+p["i.LIGHTNING"],p["i.all"]+p["i.ARCANE"],p["combat_spellcrit"]+cc,cp,
                p["m.spell/air"],p["m.spell/arcane"],p["m.spell/storm"],p["m.spell/divination"],
                p["max_mana"]+5*p["wil"],p["p.LIGHTNING"]+p["p.all"],p["combat_spellpower"],
                p["staff_more.LIGHTNING"],p["staff_more.ARCANE"],p["spells_bonus_level"]]
    if arrow:
        assert kind in ("","PHYSICAL") and p["dam"]>0
    return [p["dam"] if arrow else 0,p["range"] if arrow else 0,
            p["combat_physcrit"]+cc+((p["crit"] or 1) if arrow else 0),
            cp+(p["power"] if bow else 0),p["m.technique/marksmanship"],p["m.technique/archery-training"],
            p["combat_damrange"],p["mult"]-1 if bow and p["mult"] else 0,
            *[p["i.all"]+p["i."+k] for k in TYPES],*[p["r."+k] for k in TYPES]]


def spell(x, i, detail=False, ranks=None, bonus=0, flat=0):
    light,arc,cc,cp,air,arcane,storm,div,mana,pen,sp,light_more,arc_more,levels = x
    a,b,c,d,e,f = ranks or RANKS[i]
    # Equipment bonus, when trialled, applies before mastery and only to learned talents.
    extra = bonus if isinstance(bonus,tuple) else (bonus,)*4
    air_rank,arcane_rank,storm_rank,div_rank = (v+levels for v in extra)
    thunder = light + (tempest((e+storm_rank)*(1.3+storm)) if e else 0)
    chance = np.clip(5+cc+(talent((f+div_rank)*(1.3+div),2,12) if f else 0),0,100)
    crit = 1+chance/100*(1+cp/100)
    mult = crit*(1+thunder/100)*(1+light_more/100)
    bolt = (talent((a+air_rank)*(1.3+air),20,350)*2/3+flat)*mult
    thrust = talent((b+arcane_rank)*(1.3+arcane),20,230)*crit*(1+arc/100)*(1+arc_more/100)
    chain = (talent((c+air_rank)*(1.3+air),28,330)*5/6+.75*flat)*mult if c else bolt*0
    shock = (talent((d+storm_rank)*(1.3+storm),25,280)*2/3+.5*flat)*mult if d else bolt*0
    # Six opening actions. An unavailable skill is an empty action, never a fictitious extra bolt.
    turn = (2*bolt+2*thrust+chain+shock)/6
    if not detail:
        return turn
    metrics = dict(turn=turn,bolt=bolt,chain=chain,thrust=thrust,shock=shock,light_inc=thunder,
                gear_light=light,arc_inc=arc,crit=chance,crit_bonus=cp,mana=mana,spellpower=sp,
                air_mastery=air,gear_pen=pen)
    if np.any(light_more) or np.any(arc_more):
        metrics.update(staff_light_more=light_more,staff_arc_more=arc_more)
    if np.any(levels):
        metrics["staff_spell_levels"] = levels
    return metrics


def archer(x, i, detail=False):
    dam,span,cc,cp,training,steady,dr,mult = x[:8]
    inc,flat = x[8:20],x[20:]
    rank = TRAINING[i]
    base = weapon(dam,rank*(1.3+training),span+dr)
    chance = np.clip(cc,0,100)
    shot = base*(1+inc[0]/100) + np.sum(flat*(1+inc/100),axis=0)
    shot *= .9*(1+mult)*(1+.9*chance/100*(1+cp/100))
    turn = shot*rotation(rank*(1.3+steady))
    if not detail:
        return turn
    return dict(turn=turn,shot=shot,steady=3*turn-2*shot,dam=dam,base=base,flat=flat.sum(axis=0),
                flat_phys=flat[0],phys_inc=inc[0],crit=chance,crit_bonus=cp)


def defended(total, metrics, pen, i, mage):
    # A common test dummy, with 240 effective armour (after APR) and 25% resistance.
    # Non-linear armour is applied separately at mean weapon rolls for all four hit types.
    def after_res(p):
        return 1-np.maximum(0,25-np.maximum(0,p))/100
    if mage:
        storm = RANKS[i][4]
        # Tempest at 5/5 is already at least 50% penetration.
        light = after_res(pen[3]+(50 if storm else 0))
        return ((metrics["turn"]*6-2*metrics["thrust"])*light +
                2*metrics["thrust"]*after_res(pen[9]))/6
    raw = total[20:].copy()
    raw[0] += metrics["base"]
    raw *= (1+total[8:20]/100)*(1+total[7])
    def hit(m):
        parts = raw*m
        parts[0] *= 1-np.minimum(.75,240/(240+10*parts[0]))
        return np.sum(parts*after_res(pen),axis=0)
    chance = .9*metrics["crit"]/100
    def expected(m):
        return .9*((1-chance)*hit(m)+chance*hit(m*(2+total[3]/100)))
    return (expected(1)*2+expected(rotation(TRAINING[i]*(1.3+total[5]))*3-2))/3


def allowed(group, mage):
    if mage:
        return group not in ("longbow","arrow","light")
    return group not in ("staff","cloth")


def effects(x, i, mage):
    # One change at a time on the same loadout. Interactions mean the results cannot be added.
    fields = ({"increased":[0,1], "critical":[2,3], "mastery":[4,5,6,7]} if mage else
              {"increased":slice(8,20), "critical":[2,3], "flat":slice(20,32)})
    for key,idx in fields.items():
        test=x.copy()
        test[idx]=0
        if key=="critical" and not mage:
            test[2]=3  # Unmodified T5 arrows.
        yield key,(spell if mage else archer)(test,i)
    if mage:
        if np.any(x[11:13]):
            test=x.copy()
            test[11:13]=0
            yield "staff_more",spell(test,i)
        if np.any(x[13]):
            test=x.copy()
            test[13]=0
            yield "staff_spell_levels",spell(test,i)
        yield "chain5",spell(x,i,ranks=(5,5,5,1,5,5))
        yield "chain5_shock5",spell(x,i,ranks=(5,5,5,5,5,5))
    else:
        test=x.copy()
        test[0]=53.5
        yield "arrow53.5",archer(test,i)


def opportunities(budget, route, pool, n):
    rng = np.random.default_rng(SEED + int(route=="Rowan"))
    offers = []
    for key in ("1staff1b","1longbow1b","1arrow1b"):
        offers.append((key,rng.choice(pool[key],size=n),None))
    for r in budget:
        if r["route"]!=route:
            continue
        key = r["stage"]+r["family"]+r["tier"]
        for j in range(int(r["count"])):
            basic = rng.choice(pool[key+"b"],size=n)
            q = r["quality"]
            rolled = basic if q=="b" else rng.choice(pool[key+q],size=n)
            offers.append((key+q,rolled,basic))
    return offers


def shortlist(offers, mage, mode):
    # At most one item per opportunity. Two rings may share a name, never a pickup.
    added = defaultdict(list)
    for key,rolled,basic in offers:
        stage,group,q = int(key[0])-1,key[1:-2],key[-1]
        slot = SLOTS[group]
        if not allowed(group,mage) or (mode=="core" and slot not in CORE):
            continue
        if mode=="focus" and slot not in FOCUS:
            continue
        if mode=="ordinary" and q not in "be":
            continue
        if mode=="white" and slot not in ("staff","longbow","arrow"):
            continue
        chosen = basic if mode=="white" and basic is not None else rolled
        added[slot].append((stage,chosen))
    return {s: (np.array([t for t,_ in a]),np.stack([ids for _,ids in a])) for s,a in added.items()}


def fit(candidates, values, mage, i, n, scorer=None):
    # Two complete passes over slots, judging each candidate on the rest of the build.
    order = MAGE if mage else BOW
    score = scorer or (spell if mage else archer)
    load = {s:np.zeros(n,dtype=int) for s in order}
    total = np.zeros((values.shape[1], n))
    rings = {"ring":np.full(n,-1), "ring2":np.full(n,-1)}
    col = np.arange(n)
    for sweep in range(2):
        for s in order:
            slot = "ring" if s=="ring2" else s
            if slot not in candidates:
                continue
            times,items = candidates[slot]
            k = int(np.searchsorted(times,i,side="right"))
            if not k:
                continue
            ids = items[:k]
            total -= values[load[s]].T
            # Avoid building large arrays of entirely irrelevant candidates.
            active = np.any(np.any(values[ids]!=0,axis=2),axis=1)
            if not active.any():
                continue
            idx = np.flatnonzero(active)
            ids = ids[idx]
            scores = score(values[ids].transpose(2,0,1)+total[:,None,:],i)
            if s in rings:
                other = rings["ring2" if s=="ring" else "ring"]
                scores[idx[:,None]==other[None,:]] = -np.inf
            pick = scores.argmax(axis=0)
            keep = scores[pick,col] > score(total,i)+1e-7
            if s in rings:
                rings[s]=np.where(keep,idx[pick],-1)
            load[s]=np.where(keep,ids[pick,col],0)
            total += values[load[s]].T
    assert not np.any((rings["ring"]>=0) & (rings["ring"]==rings["ring2"]))
    assert np.allclose(total,sum(values[ids].T for ids in load.values()))
    return total,load


def run(rows,n):
    verify(rows)
    anchor()
    budget = read_budget()
    pool = defaultdict(list)
    items = [None]
    for r in rows:
        if r[0]=="item":
            pool[r[1]].append(len(items))
            items.append(r)
    assert set(pool)==set(plan().split(","))
    assert len({len(v) for k,v in pool.items() if k[-1]!="b"})==1
    print("Items",len(items)-1,"strata",len(pool),"draws",n)
    pen = np.zeros((len(items),len(TYPES)))
    for index,r in enumerate(items[1:],1):
        m = params(r[7])
        pen[index]=[m.get("p."+t,0)+m.get("p.all",0) for t in TYPES]
    summary,detail,kits,contrib,comparisons,early,changes = [],[],[],[],[],[],[]
    for mage in (True,False):
        build = "mage" if mage else "bow"
        main = "Iris" if mage else "Rowan"
        metric = spell if mage else archer
        values = np.zeros((len(items),MAGE_FIELDS if mage else 32))
        for index,r in enumerate(items[1:],1):
            if allowed(r[1][1:-2],mage) and not (mage and r[5]=="1"):
                values[index] = features(r,mage)
        for route in (main,"Rowan" if mage else "Iris"):
            offers = opportunities(budget,route,pool,n)
            modes = ("white","core","focus","ordinary","full") if route==main else ("focus","full")
            results = {}
            for mode in modes:
                opts = shortlist(offers,mage,mode)
                seq=[]
                for i,level in enumerate(LEVELS):
                    total,load = fit(opts,values,mage,i,n)
                    metrics = metric(total,i,True)
                    worn_pen = sum(pen[v].T for v in load.values())
                    metrics["defended"]=defended(total,metrics,worn_pen,i,mage)
                    seq.append(metrics)
                    turn = metrics["turn"]
                    p10,p50,p90 = np.percentile(turn,[10,50,90])
                    ref = HP[main][i]
                    summary.append([build,route,mode,i+1,level,p10,p50,p90,ref,100*p50/ref,
                                    np.median(metrics["bolt"]) if mage else "", "" if mage else TARGET[i],
                                    "" if mage else 100*(turn>=TARGET[i]).mean(),n])
                    if mode=="focus" and route==main and i==5:
                        for key,altered in effects(total,i,mage):
                            changes.append([build,key,p50,np.median(altered),100*(np.median(altered)/p50-1)])
                    for name,v in metrics.items():
                        detail.append([build,route,mode,i+1,level,name,*np.percentile(v,[10,50,90])])
                    if not mage and mode=="focus" and i in (1,3):
                        remove_key = "2arrow3r" if i==1 else "4arrow5r"
                        limited = [o for o in offers if o[0]!=remove_key]
                        if len(limited)<len(offers):
                            adjusted,_ = fit(shortlist(limited,mage,mode),values,mage,i,n)
                            early.append([route,level,remove_key,p50,np.median(archer(adjusted,i))])
                    if mode in ("focus","full") and route==main:
                        rid = int(np.argmin(np.abs(turn-p50)))
                        for s,indices in load.items():
                            r = items[indices[rid]]
                            if r:
                                kits.append([build,mode,level,float(turn[rid]),s,indices[rid],*r[1:]])
                            # Leave the weapon base in place to score non-weapon slots only.
                            if s not in ("staff","arrow","longbow"):
                                delta = turn-metric(total-values[indices].T,i)
                                contrib.append([build,mode,level,s,delta.mean(),np.median(delta),100*(delta>1e-6).mean()])
                results[mode] = seq
                print(build,route,mode," ".join(f"{np.median(m['turn']):.1f}" for m in seq),flush=True)
            if route==main:
                for i,level in enumerate(LEVELS):
                    t = results["focus"][i]["turn"]
                    w = results["white"][i]["turn"]
                    for title,vec in (("gear_pct",100*(t/w-1)),("step_pct",100*(t/results["focus"][i-1]["turn"]-1) if i else t*0)):
                        comparisons.append([build,level,title,*np.percentile(vec,[10,50,90])])
                    if not mage:
                        m=results["focus"][i]
                        for k,v in {"flat40":m["flat"]>=40,"physical115":m["phys_inc"]>=115,
                                    "critical25":m["crit"]>=25,"target":t>=TARGET[i]}.items():
                            comparisons.append([build,level,k,"",100*v.mean(),""])
    write("growth.csv","build route mode stage level p10 median p90 ref_hp hit_pct bolt target reach_pct draws".split(),summary)
    write("effects.csv","build change before after delta_pct".split(),changes)
    write("metrics.csv","build route mode stage level stat p10 median p90".split(),detail)
    write("kits.csv","build mode level turn slot sample key base name affixes antimagic damtype mods".split(),kits)
    write("slot.csv","build mode level slot mean_loss median_loss used_pct".split(),contrib)
    write("early.csv","route level remove before after".split(),early)
    write("comparison.csv","build level stat p10 median p90".split(),comparisons)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--draws",type=int,default=4096)
    p.add_argument("--capture",type=Path)
    args = p.parse_args()
    source = DEST/"rolls.tsv.gz"
    if args.capture:
        data=args.capture.read_bytes()
        assert data.endswith(b"DONE\n")
        source.write_bytes(gzip.compress(data,mtime=0))
    run(read(source),args.draws)
