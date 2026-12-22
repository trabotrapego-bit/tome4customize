"""Staff prefix experiment. Fixed suffix pool and abilities, no inherent rank bonus."""
import argparse
import copy
import csv
from collections import defaultdict, Counter
import math
import gzip
from pathlib import Path
import numpy as np

from budget import DEST, LEVELS, read_budget
from forecast import MAGE_FIELDS, SEED, features, fit, opportunities, params, read, shortlist, spell, verify, write
from talent_trial import N

# Iris, last player profile of each benchmark, excluding spell/objects.
# Indices 0..3 feed the direct hit model, the other categories have no
# offensive effect on these six actions.
TREES = ["air","arcane","storm","divination","aegis","conveyance","fire","temporal","water","earth",
         "aether","wildfire","stone","ice","phantasm","meta"]
KNOWN = [[0,1,4,5,6,7], [0,1,2,4,5,6,7,8], *[list(range(9))]*2, *[list(range(10))]*2]
MODES = ("slot_only","known","fixed16","fixed16_rare2","target_air","global97","global97_tuned")


def shared_pool():
    with (DEST/"spell-trees.csv").open(encoding="utf-8-sig") as f:
        trees={row['tree'] for row in csv.DictReader(f)}
    primary=['spell/'+k for k in TREES[:4]]
    assert len(trees)==97 and set(primary)<=trees
    return primary+sorted(trees-set(primary))


def staff_score(x,i,detail=False):
    return spell(x[:MAGE_FIELDS],i,detail,bonus=tuple(x[-5:-1]),flat=x[-1])


def chances(weapons):
    # Exact conditional probabilities from each stratum's empirical rates.
    counts,eligible,joint,budget=Counter(),Counter(),Counter(),Counter()
    for r in weapons:
        k=r[1]
        counts[k]+=1
        if "trial_prefix=" in r[7] and r[5]=="0":
            eligible[k]+=1
            joint[k]+=int("trial_flat=" in r[7])
    for r in read_budget():
        if r["family"]=="staff" and r["route"]=="Iris":
            budget[r["stage"]+"staff"+r["tier"]+r["quality"]]+=int(r["count"])
    summary=[]
    for size in (1,8,10,16,32,len(shared_pool())):
        for i,lv in enumerate(LEVELS,1):
            keys=[k for k in budget if int(k[0])<=i]
            def chance(pool=eligible,branch=1,tier=0,repeat=1):
                miss=math.prod((1-branch*pool[k]/counts[k]/size)**(repeat*budget[k])
                               for k in keys if int(k[-2])>=tier)
                return 100*(1-miss)
            summary.append([size,lv,sum(budget[k] for k in keys),
                            sum(budget[k]*eligible[k]/counts[k] for k in keys),
                            chance(),chance(branch=.5),chance(tier=5),chance(joint),chance(branch=.05,tier=5),
                            chance(repeat=2),chance(repeat=3)])
    write("staff-odds.csv","pool_size level staffs expected_prefix any_target_pct one_branch_pct t5_pct target_with_flat_pct optional_plus2_pct double_loot_pct triple_loot_pct".split(),summary)


def sample(weapons, other):
    items = [None]+other+weapons
    pool = defaultdict(list)
    values = np.zeros((len(items),MAGE_FIELDS+5))
    info = np.zeros((len(items),3),dtype=int)
    for j,r in enumerate(items[1:],1):
        k=r[1]
        pool[k].append(j)
        if r[5]!="0":
            continue
        values[j,:MAGE_FIELDS]=features(r,True)
        if "staff" not in k:
            continue
        p=params(r[-1])
        values[j,-1]=p.get("trial_flat",0)
        if p.get("trial_prefix"):
            assert r[0]=="item" and "tutored (test)" in r[4] and int(k[-2])>=3
            info[j]=int(k[0]),int(k[-2]),int(p["hands"])
    for key in list(pool):
        if "staff" in key:
            pool.setdefault(key[:-1]+"b",pool["1staff1b"])
    opts=shortlist(opportunities(read_budget(),"Iris",pool,N),True,"focus")
    # Roll the new affix's value and branch once per pickup, not once per
    # underlying bootstrap row. Reuse that outcome at all later checkpoints.
    times,staff=opts["staff"]
    assert len(times)==96
    chosen=info[staff,0]>0
    source=staff[chosen]
    first=len(items)
    staff[chosen]=np.arange(first,first+len(source))
    values=np.concatenate((values,values[source]))
    return opts,values,info[source],first


def simulate(rows):
    verify(rows)
    other=[r for r in read(DEST/"rolls.tsv.gz") if r[0]=="item" and "staff" not in r[1]]
    results=[]
    for tag in ("control","item"):
        weapons=[r for r in rows if r[0]==tag]
        prefixes=[r for r in weapons if "trial_prefix=" in r[7]]
        if tag=="item":
            chances(weapons)
        print(tag,len(weapons),len(prefixes),"with flat",sum("trial_flat=" in r[7] for r in prefixes))
        opts,v,info,first=sample(weapons,other)
        base=v[first:].copy()
        stage,tier,hands=info.T
        rng=np.random.default_rng(SEED+3)
        school=np.zeros(len(info),dtype=int)
        for i,ids in enumerate(KNOWN,1):
            mask=stage==i
            school[mask]=rng.choice(ids,size=mask.sum())
        # T3 0.15..0.25, T4 0.20..0.30, T5 0.30..0.40. Halve for short staves.
        amount=(np.array([0,0,0,15,20,30])[tier]+rng.integers(0,11,len(info)))*hands/200
        shared_rng=copy.deepcopy(rng)
        shared=shared_rng.integers(len(shared_pool()),size=len(info))
        fixed=rng.integers(len(TREES),size=len(info))
        kind=rng.random(len(info))
        rare=rng.random(len(info))
        np.testing.assert_array_equal(kind,shared_rng.random(len(info)))
        times,staff=opts["staff"]
        assert len(info)==int(np.sum(staff>=first))
        for mode in (("control",) if tag=="control" else MODES):
            v[first:]=base
            enabled=mode not in ("slot_only","control")
            rank=(kind<.5)&enabled
            spec=(~rank)&enabled
            tree=school if mode=="known" else np.zeros_like(school) if mode=="target_air" else shared if mode.startswith('global') else fixed
            mastery=amount-np.where(tier==5,.05*hands/2,0) if mode=="global97_tuned" else amount
            power=np.where((mode=="fixed16_rare2")&(rare<.1)&(tier==5),2,1)
            direct_rank=rank & (tree<4)
            direct=spec & (tree<4)
            v[first+np.flatnonzero(direct_rank),MAGE_FIELDS+tree[direct_rank]]=hands[direct_rank]*power[direct_rank]/2
            v[first+np.flatnonzero(direct),4+tree[direct]]+=mastery[direct]
            target=np.zeros(len(v),dtype=bool)
            target[first:]=(tree==0)&enabled
            for i,lv in enumerate(LEVELS):
                x,kit=fit(opts,v,True,i,N,scorer=staff_score)
                m=staff_score(x,i,True)
                ids=kit["staff"]
                active=ids[ids>=first]-first
                spec_n=int(np.sum(spec[active]))
                rank_n=int(np.sum(rank[active]))
                assert spec_n+rank_n<=N
                seen=np.any(target[staff[times<=i]],axis=0)
                worn=target[ids]
                assert np.all(~worn|seen)
                results.append([mode,lv,*np.percentile(m["turn"],[10,50,90]),np.median(m["bolt"]),
                                100*spec_n/N,100*rank_n/N,100*seen.mean(),100*worn.mean(),
                                100*np.mean(worn&(x[-1]>0)),
                                np.median(m["turn"][worn]) if worn.any() else ""])
    write("staff-prefix.csv","mode level turn_p10 turn_median turn_p90 bolt_median mastery_used_pct rank_used_pct air_seen_pct air_used_pct air_with_flat_pct air_users_turn".split(),results)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--capture",type=Path)
    args=parser.parse_args()
    source=DEST/"staff-prefix.tsv.gz"
    if args.capture:
        raw=args.capture.read_bytes()
        assert raw.endswith(b"DONE\n")
        source.write_bytes(gzip.compress(raw,mtime=0))
    simulate(read(source))
