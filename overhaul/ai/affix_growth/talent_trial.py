"""Test inherent spell/mind ranks with a competing, randomly generated suffix.

The two item pools use independent engine rolls. Within a pool all policies
share exact pickup opportunities and can reselect their equipment.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import numpy as np

from budget import DEST, weapon_plan, read_budget, LEVELS
from forecast import (MAGE_FIELDS, SEED, features, fit, opportunities, params, read, shortlist,
                      spell, talent, verify, write)

N = 4096
MODES = {"control":("current","rank1","rank2","late2"),
         "item":("mute","mute_rank1","flat","flat_rank1","flat_rank2","flat_late2")}


def rank_bonus(mode,tier,hands,stage):
    if mode in ("current","flat","mute") or tier<4:
        return 0
    extra = tier==5 and (mode.endswith("rank2") or mode.endswith("late2") and stage==6)
    return (1+int(extra))*hands/2


def staff_score(x,i,detail=False):
    return spell(x[:MAGE_FIELDS],i,detail,bonus=x[-2],flat=x[-1])


def mind_score(x):
    inc,crit,power,mastery,bonus,flat=x
    raw=talent((5+bonus)*(1.3+mastery),10,300)
    return (raw+flat)*(1+inc/100)*(1+np.clip(5+crit,0,100)/100*(1+power/100))


def mind_draws(pool):
    with (DEST/"mind-budget.csv").open(encoding="utf8") as f:
        keys=["1mindstar1b"]*2
        for r in csv.DictReader(f):
            keys+=[r["stage"]+"mindstar"+r["tier"]+r["quality"]]*int(r["count"])
    rng=np.random.default_rng(SEED+2)
    return np.stack([rng.choice(pool[key],size=N) for key in keys])


def choose_pair(values,ids):
    # Two complete passes over the hands. No pickup can occupy both.
    col=np.arange(N)
    slots=[np.full(N,-1),np.full(N,-1)]
    current=np.zeros((6,N))
    for hand in (0,1,0,1):
        other=slots[1-hand]
        base=values[ids[other,col]].T if other[0]>=0 else current
        scores=mind_score(values[ids].transpose(2,0,1)+base[:,None,:])
        if other[0]>=0:
            scores[other,col]=-np.inf
        slots[hand]=np.argmax(scores,axis=0)
        current=base+values[ids[slots[hand],col]].T
    assert np.all(slots[0]!=slots[1])
    return current


def simulate(rows):
    verify(rows)
    budget=read_budget()
    # Keep the previous non-weapon rolls and pickup sequence in all trials.
    other=[r for r in read(DEST/"rolls.tsv.gz") if r[0]=="item" and "staff" not in r[1]]
    results=[]
    for tag,modes in MODES.items():
        weapons=[r for r in rows if r[0]==tag]
        assert {r[1] for r in weapons}==set(weapon_plan().split(","))
        items=[None]+other+weapons
        pool=defaultdict(list)
        values=np.zeros((len(items),MAGE_FIELDS+2))
        mind=np.zeros((len(items),6))
        levels=np.zeros((len(items),3),dtype=int)
        for j,r in enumerate(items[1:],1):
            key=r[1]
            pool[key].append(j)
            if "mindstar" not in key and r[5]=="0":
                values[j,:MAGE_FIELDS]=features(r,True)
            if "mindstar" not in key and "staff" not in key:
                continue
            p=defaultdict(float,params(r[-1]))
            tier,hands,stage=int(key[-2]),int(p["hands"]),int(key[0])
            flat=p["trial_flat"]
            assert hands in (1,2)
            assert bool(flat)==(" of resonance (test)" in r[4])
            if flat:
                assert tag=="item" and key[-1]!="b" and 2*hands*tier<=flat<=4*hands*tier
            if "mindstar" in key:
                assert hands==1
                mind[j]=[p["i.all"]+p["i.MIND"],p["combat_mindcrit"]+p["combat_generic_crit"],
                         p["combat_critical_power"],p["m.psionic/psychic-assault"],0,flat]
            elif r[5]=="0":
                values[j,-1]=flat
            else:
                continue
            levels[j]=tier,hands,stage
        # The common sampler requests a white reference for every occurrence.
        # It is not selected in focus mode except for actual white pickups.
        for key in list(pool):
            if "staff" in key:
                pool.setdefault(key[:-1]+"b",pool["1staff1b"])
        print(tag,len(weapons),"staff/mind suffixes",np.count_nonzero(values[:,-1]),np.count_nonzero(mind[:,5]))
        opts=shortlist(opportunities(budget,"Iris",pool,N),True,"focus")
        draws=mind_draws(pool)
        mage_flat=values[:,-1].copy()
        mind_flat=mind[:,5].copy()
        for mode in modes:
            # Hold the random rolls and suffix slot fixed, turn the effect off,
            # and allow the character to switch back to an alternative weapon.
            values[:,-1]=0 if mode.startswith("mute") else mage_flat
            mind[:,5]=0 if mode.startswith("mute") else mind_flat
            bonuses=np.zeros(len(items))
            for j in np.flatnonzero(levels[:,0]):
                bonuses[j]=rank_bonus(mode,*levels[j])
            values[:,-2]=bonuses
            mind[:,4]=bonuses
            for i,lv in enumerate(LEVELS):
                total,kit=fit(opts,values,True,i,N,scorer=staff_score)
                m=staff_score(total,i,True)
                assert np.all(total[-2]==values[kit["staff"],-2])
                results.append(["Iris",mode,lv,*np.percentile(m["turn"],[10,50,90]),np.median(m["bolt"]),
                                np.mean(total[-2]),100*np.mean(total[-1]>0),100*np.mean(total[-2]==2)])
            pair=choose_pair(mind,draws)
            assert np.max(pair[4])<=2
            results.append(["Mind Sear",mode,46,"","","",np.median(mind_score(pair)),np.mean(pair[4]),
                            100*np.mean(pair[5]>0),100*np.mean(pair[4]==2)])
    write("talent-trial.csv","build mode level turn_p10 turn_median turn_p90 single_median mean_rank_bonus suffix_used_pct plus_two_pct".split(),results)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--capture",type=Path)
    args=parser.parse_args()
    source=DEST/"talent-weapons.tsv.gz"
    if args.capture:
        raw=args.capture.read_bytes()
        assert raw.endswith(b"DONE\n")
        source.write_bytes(gzip.compress(raw,mtime=0))
    simulate(read(source))
