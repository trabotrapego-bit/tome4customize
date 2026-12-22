"""Read-only staff review. Pair pickups across policies, then isolate the worn affix."""
from collections import Counter
import csv

import numpy as np

from budget import DEST, read_budget
from forecast import MAGE_FIELDS, SEED, fit, read, talent, verify
from staff_trial import KNOWN, N, TREES, sample, staff_score

# Base module, 93 distinct class trees plus four evolution trees. See global-review.md.
SHARED_SIZE = 97


def odds(weapons):
    budget = {r["stage"] + "staff" + r["tier"] + r["quality"]: int(r["count"])
              for r in read_budget() if r["route"] == "Iris" and r["family"] == "staff"}
    counts = Counter(r[1] for r in weapons)
    prefix = [r for r in weapons if r[5] == "0" and "trial_prefix=" in r[7]]
    sizes = np.array([counts[k] for k in budget])
    n = np.array(list(budget.values()))

    def rate(subset):
        hist = Counter(r[1] for r in subset)
        return np.array([hist[k] for k in budget]) / sizes

    def hit(p):
        return 100 * (1 - np.prod((1 - p) ** n, axis=-1))

    p = rate(prefix)
    short = [r for r in prefix if "hands=1" in r[7]]
    joint = [r for r in prefix if "trial_flat=" in r[7]]
    full5 = rate([r for r in prefix if "hands=2" in r[7] and r[1][-2] == "5"])
    print("staffs, prefixes, short, joint, expected prefixes", n.sum(), len(prefix), len(short), len(joint), n @ p)
    print("any tree, air, either of two, both separately, any of four (%)",
          hit(p), hit(p/16), hit(p/8), 2*hit(p/16)-hit(p/8), hit(p/4))
    print("air with flat, short air, full T5 air top mastery, optional full +2 (%)",
          hit(rate(joint)/16), hit(rate(short)/16), hit(full5/16/2/11), hit(full5/16/2/10))
    # Resample the prefix flag in each engine stratum. Route and budget stay fixed.
    draws = np.random.default_rng(SEED).binomial(sizes, p, size=(20000, len(p)))
    print("air bootstrap P2.5/P97.5 (%)", np.percentile(hit(draws/sizes/16), [2.5, 97.5]))
    key = "6staff5e"
    extra = sum(r[1] == key for r in prefix) / counts[key]
    for k in (25, 50, 100):
        print("air after additional T5 ego staffs", k, 100-(100-hit(p/16))*(1-extra/16)**k)
    for pts in (1, 5):
        levels = np.array([(pts+1)*1.3, (pts+2)*1.3, pts*1.6, pts*1.65, pts*1.7])
        print("lightning at", pts, "points, +1/+2/.30/.35/.40 (%)",
              100*(talent(levels, 20, 350)/talent(pts*1.3, 20, 350)-1))

    per_tree = p/SHARED_SIZE
    print("Shared pool, trees", SHARED_SIZE)
    print("air, one branch, T5, with flat, short, both air and storm (%)",
          hit(per_tree), hit(per_tree/2), hit(rate([r for r in prefix if r[1][-2] == "5"])/SHARED_SIZE),
          hit(rate(joint)/SHARED_SIZE), hit(rate(short)/SHARED_SIZE), 2*hit(per_tree)-hit(2*per_tree))
    print("any of 1..17 eligible trees (%)", hit(np.arange(1, 18)[:, None]*per_tree))
    print("air bootstrap P2.5/P97.5 (%)", np.percentile(hit(draws/sizes/SHARED_SIZE), [2.5, 97.5]))
    print("air after 100 additional T5 ego staffs (%)", 100-(100-hit(per_tree))*(1-extra/SHARED_SIZE)**100)
    # Sensitivity only. Multiplying stratum rates is not equivalent to editing rarity.
    for target in (5, 8, 10, 12, hit(p/16)):
        lo, hi = 0, 1/p.max()
        assert hit(per_tree*hi) >= target
        for _ in range(40):
            mid = (lo+hi)/2
            if hit(per_tree*mid) < target:
                lo = mid
            else:
                hi = mid
        print("target %, rate factor, expected prefixes", target, hi, hi*(n @ p))


def shared_examples():
    # Spell or weapon multipliers alone, before crit, gear and target mitigation.
    # These are level comparisons, not assertions that every attack permits a staff.
    level = np.array([6.5, 7.8, 8.25])
    print("level", level)
    print("Lightning", talent(level, 20, 350)*2/3)
    print("Repulsion Blast", talent(level, 20, 210))
    print("Eldritch Blow multiplier", .6+(.4+talent(level, 50, 300)/100)*np.sqrt(level/5))
    print("Arrow Stitching multiplier", .4+.6*np.sqrt(level/5))
    for m in (1., 1.3):
        print("Soul Rot, mastery", m, "5 points, +1, +0.35",
              talent(np.array([5*m, 6*m, 5*(m+.35)]), 20, 250))


def compare(pickups, size):
    opts, base, info, first = pickups
    stage, tier, hands = info.T
    rng = np.random.default_rng(SEED+3)
    # Advance through staff_trial's learned-tree draws to use exactly its pickup IDs.
    for i, trees in enumerate(KNOWN, 1):
        rng.choice(trees, size=(stage == i).sum())
    roll = rng.integers(0, 11, len(info))
    # Keep IDs 0..3 for Air, Arcane, Storm and Divination. The rest are distinct
    # equiprobable outcomes with no direct effects in this particular rotation.
    school = rng.integers(size, size=len(info))
    rank = rng.random(len(info)) < .5
    upgrade = (rng.random(len(info)) < .1) & (tier == 5) & rank
    with (DEST/"staff-prefix.csv").open(encoding="utf-8-sig") as f:
        reference = {r["mode"]: r for r in csv.DictReader(f) if r["level"] == "46"}

    def masks(ids):
        affix = ids - first
        air = (affix >= 0) & (school[affix.clip(min=0)] == 0)
        return air, air & rank[affix.clip(min=0)], air & upgrade[affix.clip(min=0)]

    offers = opts["staff"][1]
    air_seen, _, boosted_seen = masks(offers)
    seen = air_seen.any(axis=0)
    print("pool size, draws, seen air count, seen air %", size, N, seen.sum(), 100*seen.mean())
    if size == SHARED_SIZE:
        modes = ("slot_only", "fixed97", "T5_25_35")
    else:
        modes = ("slot_only", "fixed16", "fixed16_rare2", "T5_25_35", "narrow")
        print("seen upgraded air, upgraded short air pickups",
              boosted_seen.any(axis=0).sum(), np.sum(hands[offers[boosted_seen]-first] == 1))
    baseline, original = None, None
    for mode in modes:
        values = base.copy()
        if mode != "slot_only":
            top = 25 if mode in ("T5_25_35", "narrow") else 30
            mastery = np.array([0, 0, 0, 15, 20, top])[tier] + roll * (.5 if mode == "narrow" else 1)
            amt = np.where(rank, 1 + (upgrade & (mode == "fixed16_rare2")).astype(int), mastery/100)
            idx = np.flatnonzero(school < 4)
            col = np.where(rank, MAGE_FIELDS, 4) + school
            values[first+idx, col[idx]] += amt[idx]*hands[idx]/2
        x, kit = fit(opts, values, True, 5, N, scorer=staff_score)
        ids = kit["staff"]
        active = staff_score(x, 5, True)
        turn = active["turn"]
        pts = np.percentile(turn, [10, 50, 90, 99])
        print(mode, "turn P10/P50/P90/P99", pts)
        if mode in reference:
            row = reference[mode]
            np.testing.assert_allclose(pts[:3], [float(row[k]) for k in ("turn_p10", "turn_median", "turn_p90")])
        if mode == "slot_only":
            baseline = active
            continue
        # Keep all other gear, skills, and the staff's native stats and flat suffix.
        mute = staff_score(x-(values[ids]-base[ids]).T, 5, True)
        gain = 100*(turn/baseline["turn"]-1)
        same = 100*(turn/mute["turn"]-1)
        bolt = 100*(active["bolt"]/baseline["bolt"]-1)
        air, ranked, boosted = masks(ids)
        assert np.all(~air | seen)
        print("air equipped %, among seen %", 100*air.mean(), 100*air[seen].mean())
        if mode in reference:
            np.testing.assert_allclose(100*air.mean(), float(row["air_used_pct"]))
        print("positive, >5%, >10%, >20%, median %, mean %, P99 %",
              *(sum(gain > k) for k in (1e-6, 5, 10, 20)), np.median(gain), gain.mean(), np.percentile(gain, 99))
        groups = {"air": air, "mastery": air & ~ranked, "rank": ranked}
        if mode == "fixed16":
            original = air
        if mode == "fixed16_rare2":
            groups["upgraded"] = boosted
            print("new air users, lost air users, upgraded among prior air users",
                  sum(air & ~original), sum(original & ~air), sum(boosted & original))
        for name, chosen in groups.items():
            if not chosen.any():
                print(name, 0)
                continue
            print(name, int(chosen.sum()), "net P10/P50/P90/max %, same P50 %, net bolt P50 %",
                  np.percentile(gain[chosen], [10, 50, 90, 100]), np.median(same[chosen]), np.median(bolt[chosen]))


if __name__ == "__main__":
    rows = read(DEST/"staff-prefix.tsv.gz")
    verify(rows)
    items = [r for r in rows if r[0] == "item"]
    odds(items)
    shared_examples()
    other = [r for r in read(DEST/"rolls.tsv.gz") if r[0] == "item" and "staff" not in r[1]]
    pickups = sample(items, other)
    assert TREES[:4] == ["air", "arcane", "storm", "divination"]
    for size in (len(TREES), SHARED_SIZE):
        compare(pickups, size)
