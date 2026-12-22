"""Offline what-if for matched spell and mind hits. No changes to game data."""
from collections import defaultdict
import csv
import numpy as np

from forecast import (DEST, LEVELS, RANKS, MAGE_FIELDS, features, fit, opportunities, read,
                      read_budget, shortlist, spell, talent, write)

BASE = np.array([0., 0., 4., 12., 24., 40.])  # indices 1..5, two hands
END = 40.  # optional, high-peak unlock, tier 5 only


def staff():
    # Keep the exact baseline choices for a paired comparison. No second weapon.
    pool = defaultdict(list)
    items = [None]
    for r in read(DEST/"rolls.tsv.gz"):
        if r[0]=="item":
            pool[r[1]].append(len(items))
            items.append(r)
    values = np.zeros((len(items),MAGE_FIELDS))
    tier = np.zeros(len(items),dtype=int)
    share = np.zeros(len(items))
    for j,r in enumerate(items[1:],1):
        if r[5]=="1":
            continue
        values[j]=features(r,True)
        if r[1][1:-2]=="staff":
            tier[j]=int(r[1][-2])
            names = {s.strip() for s in r[4].split("|")}
            share[j]=.5 if names & {"short","magewarrior's short"} else 1
    with (DEST/"growth.csv").open(encoding="utf-8-sig") as f:
        baseline=[r for r in csv.DictReader(f) if (r["build"],r["route"],r["mode"])==("mage","Iris","focus")]
    n=int(baseline[0]["draws"])
    opts=shortlist(opportunities(read_budget(),"Iris",pool,n),True,"focus")
    for i,level in enumerate(LEVELS):
        x,kit=fit(opts,values,True,i,n)
        prev=spell(x,i,True)
        slot=kit["staff"]
        t=tier[slot]
        assert np.all(t>0)
        assert np.isclose(np.median(prev["turn"]),float(baseline[i]["median"]))
        # The proposed modifier is added to matching lightning hits before increased damage and crit.
        gain=(1+prev["light_inc"]/100)*(1+prev["crit"]/100*(1+prev["crit_bonus"]/100))
        gain*=1+prev.get("staff_light_more",0)/100
        coeff=(2 + .75*(RANKS[i][2]>0) + .5*(RANKS[i][3]>0))/6
        for case,extra in (("current",0),("tier",BASE[t]),("tier_and_peak",BASE[t]+END*(t==5)*(i==5))):
            change=extra*share[slot]*gain
            yield ["Iris",level,case,100*np.mean(t==5),np.median(prev["bolt"]+change),
                   np.median(prev["turn"]+coeff*change)]


def mindstar():
    # Solipsist, Mind Sear rank 5, no other equipment, 5% base + 5% per living mindstar.
    # Only the direct hit is evaluated. Neutral target, no shield, crit multiplier 2.
    raw=float(talent(5*1.3,10,300))
    for hands in (1,2):
        for case,bonus in (("current",0),("tier",BASE[5]),("tier_and_peak",BASE[5]+END)):
            hit=(raw+bonus*.5*hands)*(1+.05+.05*hands)
            yield ["Mind Sear x"+str(hands),"T5",case,100,hit,""]


if __name__=="__main__":
    write("weapon-trial.csv",["build","level_or_tier","case","t5_pct","single_hit","six_action_mean"],
          [*staff(),*mindstar()])
