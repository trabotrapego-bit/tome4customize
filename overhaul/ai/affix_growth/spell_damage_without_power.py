"""Offline spell curve proposal. Re-run with Python and NumPy from the project root."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np

from forecast import (DEST, LEVELS, MAGE_FIELDS, RANKS, STAGES, TARGET, allowed,
                      features, fit, opportunities, read, read_budget, shortlist,
                      spell, talent, tempest)
from staff_attunement import check_staff

OUT = DEST.parent / "2026-12-22-spell-damage-without-power"
DRAWS = 4096
FULL = 6.5
# H=350. Lightning rolls from one third of its upper bound to the upper bound.
LIGHTNING = 350 * .5 * (2/3)


def records(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def write(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.DictWriter(stream, rows[0].keys())
        out.writeheader()
        out.writerows(rows)


def rank_scale(level):
    """Learned spells only. Equipment ranks count before mastery."""
    return np.where(level > 0, .2 + .8 * level / FULL, 0.)


def baseline():
    # Preserve only ratios of the original 5/5 hits. All absolute magnitudes
    # come from the new Lightning damage budget, including for the six-cast test.
    ref = {r["id"]: float(r["damage"]) for r in records(DEST / "vanilla-1.7.6-spell-reference.csv")
           if float(r["effective_level"]) == FULL and r["tier"] == "1"}
    keys = ["T_LIGHTNING", "T_MANATHRUST", "T_CHAIN_LIGHTNING", "T_SHOCK"]
    return [LIGHTNING * ref[k] / ref[keys[0]] for k in keys]


BOLT, THRUST, CHAIN, SHOCK = baseline()


def opening(x, stage, ranks=None):
    """Six actions with existing Tempest and Keen Senses, no power in direct damage."""
    light, arc, cc, cp, air, arcane, storm, div, _, _, _, ml, ma, bonus = x
    a, b, c, d, e, f = ranks or RANKS[stage]
    if e:
        light = light + tempest((e + bonus) * (1.3 + storm))
    # Keep the existing utility formula for the sustained critical chance bonus.
    if f:
        cc = cc + talent((f + bonus) * (1.3 + div), 2, 12)
    crit = 1 + np.clip(5 + cc, 0, 100) / 100 * (1 + cp / 100)
    lightning = 2 * BOLT * rank_scale((a + bonus) * (1.3 + air))
    if c:
        lightning += CHAIN * rank_scale((c + bonus) * (1.3 + air))
    if d:
        lightning += SHOCK * rank_scale((d + bonus) * (1.3 + storm))
    thrust = 2 * THRUST * rank_scale((b + bonus) * (1.3 + arcane))
    return crit / 6 * (lightning * (1 + light/100) * (1 + ml/100)
                       + thrust * (1 + arc/100) * (1 + ma/100))


def snapshots():
    heroes = defaultdict(dict)
    for row in records(OUT / "iris-mira-lightning-input.csv"):
        name = row.pop("hero")
        level = int(row.pop("level"))
        r = heroes[name][level] = {k: float(v) for k, v in row.items()}
        mult = (1 + r["inc"]/100) * (1 + r["more"]/100)
        mult *= 1 + r["crit"]/100 * ((.5 if name == "Iris" else 1) + r["cp"]/100)
        if name == "Iris":
            shape = (.2 + .8 * math.sqrt(r["rank"])) / (.2 + .8 * math.sqrt(5))
            base = (350 * shape * (20 + r["power"]) / 120)**1.04
        else:
            base = talent(r["rank"], 20, 350)
            r["new"] = LIGHTNING * rank_scale(r["rank"]) * mult
        assert math.isclose(r["light"], base * 2/3 * mult, rel_tol=1e-10)
    iris, mira = heroes["Iris"], heroes["Mira"]
    assert iris.keys() == mira.keys()
    rows = []
    for level, r in mira.items():
        original, proposed = iris[level]["light"], r["new"]
        rows.append(dict(level=level, effective=r["rank"], iris=original,
                         mira=r["light"], proposed=proposed, change_vs_iris_pct=100*(proposed/original-1),
                         staff_more_pct=r["more"], proposed_no_attunement=proposed/(1+r["more"]/100)))
    write("iris-mira-lightning-projection.csv", rows)
    return rows


def with_spell_inc(values, is_staff):
    """Derive a damage-only view from the original rolls. Leave power intact."""
    result = values.copy()
    selected = ~is_staff & (values[:, 10] > 0)
    inc = np.where(selected, np.floor(values[:, 10] + .5), 0)
    # The rotation uses two elements. Each hit receives the spell bonus once.
    result[:, :2] += inc[:, None]
    np.testing.assert_array_equal(result[:, 2:], values[:, 2:])
    np.testing.assert_array_equal(result[~selected], values[~selected])
    return result, inc


def iris_route():
    """Keep the themed staves fixed and trial bonus INC alongside non-staff power."""
    rows = []
    paired = []
    items = records(OUT / "iris-equipped-spellpower-input.csv")
    source = records(OUT / "iris-route-spell-input.csv")
    for i, (r, gear) in enumerate(zip(source, records(DEST / "iris.csv"), strict=True)):
        assert r["event"] == gear["id"] and r["level"] == gear["level"]
        power, light, arc, crit, cp, old_staff = (float(r[k]) for k in
            ("power", "light", "arc", "crit", "cp", "staff_inc"))
        a, b, c, d, e, _ = RANKS[i]

        def vanilla(rank, low, high):
            if not rank:
                return 0
            shape = (.2 + .8 * math.sqrt(1.3*rank)) / (.2 + .8 * math.sqrt(5))
            return (high * (low + power) / (low + 100) * shape)**1.04

        lightning = (2 * vanilla(a, 20, 350) * 2/3 + vanilla(c, 28, 330) * 5/6
                     + vanilla(d, 25, 280) * 2/3)
        thrust = 2 * vanilla(b, 20, 230)
        was = (lightning * (1+light/100) + thrust * (1+arc/100)) / 6 * (1+crit/100*(.5+cp/100))
        # iris.csv contains only item INC and crit. Tempest and Keen Senses enter opening once.
        x = np.zeros(MAGE_FIELDS)
        x[:4] = [float(gear[k]) for k in ("light", "arcane", "crit", "power")]
        np.testing.assert_allclose([x[0] + (tempest(1.3*e) if e else 0), x[1], x[3]], [light, arc, cp])
        x[0] -= old_staff
        neutral = opening(x, i)
        x[11:13] = old_staff + 5
        proposed = opening(x, i)
        worn = [o for o in items if o["event"] == r["event"]]
        is_staff = np.array([o["subtype"] == "staff" for o in worn])
        assert is_staff.sum() == 1
        powers = np.zeros((len(worn), MAGE_FIELDS))
        powers[:, 10] = [float(o["raw_spellpower"]) for o in worn]
        enhanced, adds = with_spell_inc(powers, is_staff)
        fixed = sum(v for o, v in zip(worn, adds) if o["fixed_artifact"] == "1")
        inc = adds.sum()
        x[:2] += inc
        rolled = opening(x, i)
        x[:2] -= fixed
        rolled_random = opening(x, i)
        x[:2] -= inc - fixed
        np.testing.assert_allclose(opening(x, i), proposed)
        paired.append(dict(level=int(r["level"]), iris_original=was, before=proposed,
            staff_power_kept=enhanced[is_staff, 10].sum(), nonstaff_power_kept=enhanced[~is_staff, 10].sum(),
            extra_spell_inc=inc, fixed_artifact_inc=fixed,
            lightning_inc=light-old_staff+inc, arcane_inc=arc+inc, after=rolled,
            random_only=rolled_random, change_vs_original_pct=100*(rolled/was-1),
            iris_panel_power=power))
        x[11:13] = 35
        rows.append(dict(level=r["level"], stage=STAGES[i], iris_original=was,
                         converted_staff_more_pct=old_staff + 5, proposed=proposed,
                         replace_only_more_with_35=opening(x, i),
                         uniform_more_to_match_iris_pct=100*(was/neutral-1)))
    write("iris-route-six-actions-projection.csv", rows)
    write("iris-nonstaff-spell-inc.csv", paired)
    return rows, paired


def equipment_pool():
    pool = defaultdict(list)
    old = [r for r in read(DEST / "rolls.tsv.gz") if r[0] == "item" and "staff" not in r[1]]
    staves = [r for r in read(DEST / "poe2-v2-staff-themes-rolls.tsv.gz") if r[0] == "item"]
    values = np.zeros((1 + len(old) + len(staves), MAGE_FIELDS))
    for idx, r in enumerate(old + staves, 1):
        key = r[1]
        pool[key].append(idx)
        if "staff" in key:
            check_staff(r, themes=True)
        if r[5] != "1" and allowed(key[1:-2], True):
            values[idx] = features(r, True)
    is_staff = np.arange(len(values)) > len(old)
    return opportunities(read_budget(), "Iris", pool, DRAWS), values, is_staff


def stages(choices, values):
    candidates = shortlist(choices, True, "focus")
    previous = records(DEST / "poe2-v2-staff-themes-growth.csv")
    rows = []
    for i, level in enumerate((*LEVELS, 50)):
        stage = min(i, len(LEVELS)-1)
        ranks = (5,)*6 if level == 50 else None

        def current(x, ix):
            return spell(x, ix, ranks=ranks)

        def proposed(x, ix):
            return opening(x, ix, ranks)

        fixed, _ = fit(candidates, values, True, stage, DRAWS, scorer=current)
        chosen, _ = fit(candidates, values, True, stage, DRAWS, scorer=proposed)
        was = np.median(current(fixed, stage))
        assert level == int(previous[i]["level"])
        np.testing.assert_allclose(was, float(previous[i]["reselected_more"]), rtol=1e-10)
        p10, median, p90 = np.percentile(proposed(chosen, stage), (10, 50, 90))
        neutral = chosen.copy()
        neutral[11:13] = 0
        no_attune = np.median(proposed(neutral, stage))
        rows.append(dict(level=level, stage=STAGES[stage], draws=DRAWS, current=was,
                         same_gear=np.median(proposed(fixed, stage)), reselected_p10=p10,
                         reselected_median=median, reselected_p90=p90, same_kit_no_attunement=no_attune,
                         reference_target=TARGET[i] if i < len(TARGET) else "",
                         uniform_more_to_target_pct=100*(TARGET[i]/no_attune - 1) if i < len(TARGET) else ""))
        print(level, *(round(x, 2) for x in (was, p10, median, p90, no_attune)))
    write("archmage-six-actions-gear-projection.csv", rows)
    return rows


def bonus_stages(choices, values, is_staff, baseline_rows):
    changed, inc = with_spell_inc(values, is_staff)
    rows = []
    for mode in ("focus", "full"):
        candidates = shortlist(choices, True, mode)
        for i, level in enumerate((*LEVELS, 50)):
            stage = min(i, len(LEVELS)-1)
            ranks = (5,)*6 if level == 50 else None

            def score(x, ix):
                return opening(x, ix, ranks)

            original, kit = fit(candidates, values, True, stage, DRAWS, scorer=score)
            fixed = sum(changed[ids].T for ids in kit.values())
            np.testing.assert_allclose(fixed[10], original[10])
            chosen, selected = fit(candidates, changed, True, stage, DRAWS, scorer=score)
            extra = sum(inc[ids] for ids in selected.values())
            base, same, new = (score(x, stage) for x in (original, fixed, chosen))
            assert np.all(same >= base - 1e-8)
            if mode == "focus":
                np.testing.assert_allclose(np.median(base), baseline_rows[i]["reselected_median"])
            lo, med, hi = np.percentile(new, (10, 50, 90))
            rows.append(dict(mode=mode, level=level, draws=DRAWS, before=np.median(base),
                             unchanged_gear=np.median(same), after=med, p10=lo, p90=hi,
                             extra_inc_median=np.median(extra), has_inc_pct=100*np.mean(extra > 0)))
    write("nonstaff-spell-inc-gear-projection.csv", rows)
    return rows


def check():
    np.testing.assert_allclose(rank_scale(np.arange(7)*1.3), [0, .36, .52, .68, .84, 1, 1.16])
    raw = np.zeros(MAGE_FIELDS)
    full = (5,)*6
    ref = {r["series"]: float(r["vanilla"]) for r in records(DEST / "poe2-v2-level50-spell-ratios.csv")
           if r["class"] == "Archmage"}
    np.testing.assert_allclose((2*BOLT + 2*THRUST + CHAIN + SHOCK)/6,
                               LIGHTNING * ref["six"] / ref["single"])
    for i in range(len(LEVELS)):
        base = opening(raw, i)
        gear = raw.copy()
        gear[10] = 1000
        np.testing.assert_allclose(opening(gear, i), base)
        for tier in (15, 20, 25, 30, 35):
            gear[11:13] = tier
            np.testing.assert_allclose(opening(gear, i), base * (1 + tier/100))
    np.testing.assert_allclose(opening(raw, 0, full), opening(raw, 5, full))
    items = np.zeros((5, MAGE_FIELDS))
    items[:, 10] = [15, 12, 4.5, -3, 0]
    items[0, 11:14] = [35, 35, 1]
    staff = np.array([True, False, False, False, False])
    result, inc = with_spell_inc(items, staff)
    np.testing.assert_array_equal(inc, [0, 12, 5, 0, 0])
    np.testing.assert_array_equal(result[:, 10], [15, 12, 4.5, -3, 0])
    np.testing.assert_array_equal(with_spell_inc(items, staff)[0], result)
    # +12 spell INC on top of 20 elemental INC is a 10% relative gain.
    items[1, :2] = 20
    result, _ = with_spell_inc(items, staff)
    np.testing.assert_allclose(opening(result[1], 0)/opening(items[1], 0), 1.1)


if __name__ == "__main__":
    check()
    route, paired = iris_route()
    choices, values, is_staff = equipment_pool()
    rolls = stages(choices, values)
    data = dict(light=snapshots(), route=route, rolls=rolls, paired=paired,
                bonusRolls=bonus_stages(choices, values, is_staff, rolls))
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    (OUT / "index.html").write_text(template.replace("__MODEL__", json.dumps(
        data, ensure_ascii=False, allow_nan=False)), encoding="utf8")
