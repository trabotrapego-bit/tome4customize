"""Compare INC to single-type MORE, or single-type MORE to themed staves."""
import argparse
from collections import Counter, defaultdict
import gzip
import math
from pathlib import Path

import numpy as np

from forecast import (DEST, LEVELS, MAGE_FIELDS, STAGES, allowed, features, fit,
                      opportunities, params, read, read_budget, shortlist, spell, verify, write)


def prior_bonus(tier, staff_power):
    # Invert the 1.7.6 continuous DR curve at R(1.3 * tier), then add the
    # raw white staff spellpower. Final actor stats never enter this calculation.
    ref = (30, 44.3, 58.6, 69, 79.4)[tier-1]
    raw = max(20*i*(i+1)/2 + (i+1)*(ref-20*i) for i in range(5)) + tier*3
    power = min(20*i + (raw-20*i*(i+1)/2)/(i+1) for i in range(5))
    return (100+staff_power)*((20+power)/(20+ref))**1.04-100


def check_staff(row, themes=False):
    p = params(row[7])
    types = {k[11:] for k in p if k.startswith("staff_more.")}
    elements = {"LIGHTNING","ARCANE","FIRE","COLD"}
    if themes:
        expected = math.floor(p["staff_power"]+.5)+5
        assert types == elements, row
        greater = row[4].split("|").count("greater ")
        assert greater <= 1 and p.get("spells_bonus_level",0) == greater, row
    else:
        expected = prior_bonus(int(row[1][-2]),p["staff_power"])
        assert types in ({"LIGHTNING"}, elements), row
    for k in types:
        assert math.isclose(p["staff_more."+k], expected, rel_tol=1e-11), row
    assert math.isclose(p["initial_more"], expected, rel_tol=1e-11), row
    return p


def simulate(rows, draws=4096, themes=False):
    verify(rows)
    staff = [r for r in rows if r[0]=="item"]
    historic = [r for r in read(DEST/"rolls.tsv.gz") if r[0]=="item"]
    assert {r[1] for r in staff} == {r[1] for r in historic if "staff" in r[1]}
    items = [None]+[r for r in historic if "staff" not in r[1]]+staff
    pool = defaultdict(list)
    current = np.zeros((len(items), MAGE_FIELDS))
    legacy = np.zeros_like(current)
    short = np.zeros(len(items), dtype=bool)
    counts = Counter()
    for j,r in enumerate(items[1:],1):
        key = r[1]
        pool[key].append(j)
        if "staff" in key:
            p = check_staff(r, themes)
            short[j] = p["hands"]==1
            counts["staves"] += 1
            counts["short"] += p["hands"]==1
            counts["greater"] += "greater " in r[4].split("|")
            counts["extra_lightning_inc"] += "i.LIGHTNING" in p
        if r[5]=="1" or not allowed(key[1:-2], True):
            continue
        current[j] = features(r, True)
        legacy[j] = current[j]
        if "staff" in key:
            if themes:
                # Previously only Greater extended lightning attunement to arcane.
                prior = prior_bonus(int(key[-2]),p["staff_power"])
                legacy[j,11:14] = prior,prior if current[j,13] else 0,0
            else:
                # The original command gave full INC for short staves too.
                legacy[j,:2] += p["staff_power"]*(current[j,11:13]>0)
                legacy[j,11:13] = 0
    print(dict(counts))
    opts = shortlist(opportunities(read_budget(), "Iris", pool, draws), True, "focus")
    result = []
    for i,lv in enumerate((*LEVELS,50)):
        stage = min(i,len(LEVELS)-1)
        ranks = (5,)*6 if lv==50 else None

        def score(x, at):
            return spell(x, at, ranks=ranks)

        old,kit = fit(opts, legacy, True, stage, draws, scorer=score)
        fixed = sum(current[ids].T for ids in kit.values())
        new,newkit = fit(opts, current, True, stage, draws, scorer=score)
        base,same,chosen = (score(x,stage) for x in (old,fixed,new))
        was_short = short[kit["staff"]]
        if not themes:
            assert not np.any(same<base-1e-6)
        a,b,c = map(np.median, (base,same,chosen))
        row = [lv,STAGES[stage],draws,a,b,c,100*(b/a-1),100*(c/a-1),
               100*np.mean(same<base-1e-6),100*np.mean(chosen<base-1e-6),
               was_short.sum(),short[newkit["staff"]].sum(),
               100*np.median(same[was_short]/base[was_short]-1) if was_short.any() else ""]
        print(*row)
        result.append(row)
    version,baseline = ("themes","old_more") if themes else ("attunement","old_inc")
    write(f"poe2-v2-staff-{version}-growth.csv",
          (f"level stage draws {baseline} same_gear_more reselected_more same_change_pct reselected_change_pct "
           "same_lower_pct reselected_lower_pct short_before short_after short_median_change_pct").split(), result)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture",type=Path,help="capture.py --count 256 --staves output")
    parser.add_argument("--themes",action="store_true",help="compare the new themed staves with the prior MORE rules")
    args = parser.parse_args()
    source = DEST/("poe2-v2-staff-themes-rolls.tsv.gz" if args.themes else "poe2-v2-staff-attunement-rolls.tsv.gz")
    if args.capture:
        raw = args.capture.read_bytes()
        assert raw.endswith(b"DONE\n")
        rows = [line.split("\t") for line in raw.decode("utf8").splitlines()]
        simulate(rows, themes=args.themes)
        source.write_bytes(gzip.compress(raw,mtime=0))
    else:
        simulate(read(source), themes=args.themes)
