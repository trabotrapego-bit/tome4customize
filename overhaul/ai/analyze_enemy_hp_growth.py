"""Compare the Linden UI observations with Rowan's recorded combat events.

The Nightmare sample is the first player-owned damage event per unit, provided
the target was at least 99.5% healthy just before the hit. The original UI
rounds displayed health percentages, so this is close to its 100% criterion.
SQLite is opened read-only and one transaction fixes the event snapshot.
"""

import argparse
import csv
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
RUN = "6cfbbc9cd5ac4328a5595ef977148168"
RANKS = {1: "critter", 2: "normal", 3: "elite", 3.2: "rare",
         3.5: "unique", 4: "boss", 5: "elite_boss"}
RANK_ORDER = tuple(RANKS.values())


def summary(values):
    if not values:
        return None
    values = sorted(values)
    def pct(q):
        pos = (len(values) - 1) * q
        lo, hi = math.floor(pos), math.ceil(pos)
        return values[lo] + (values[hi] - values[lo]) * (pos - lo)
    return {"n": len(values), "p25": pct(.25), "median": pct(.5), "p75": pct(.75)}


def finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def read_normal(path):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["纳入满血统计"] != "是":
                continue
            try:
                row = {"name": r["单位"].strip(), "level": int(r["敌人等级"]),
                       "rank": r["位阶"], "hp": float(r["面板当前生命"]),
                       "player_level": int(r["玩家等级"]), "zone": r["区域"]}
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid accepted UI observation: {r}") from exc
            if not row["name"] or row["rank"] not in RANK_ORDER or row["level"] < 1 or row["hp"] <= 0:
                raise ValueError(f"Invalid accepted UI observation: {r}")
            rows.append(row)
    return rows


def read_nightmare(path, run):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        high = db.execute("SELECT coalesce(max(id), 0) FROM events WHERE run=?", (run,)).fetchone()[0]
        winner = db.execute("SELECT winner FROM runs WHERE run=?", (run,)).fetchone()
        seen, rows, rejected = set(), [], Counter()
        for event in db.execute("SELECT session,level,zone,depth,data FROM events "
                                "WHERE run=? AND kind='damage' AND id<=? ORDER BY id", (run, high)):
            data = json.loads(event["data"])
            uid = data.get("unit")
            if data.get("owner") != "player" or not uid or uid == "player":
                continue
            if event["zone"] in ("eidolon-plane", "wilderness") or uid in seen:
                continue
            seen.add(uid)
            hp, maxhp, lev, rank = (data.get(k) for k in ("hp", "maxhp", "level", "rank"))
            if (not finite(hp) or not finite(maxhp) or maxhp <= 0 or not finite(lev)
                    or lev < 1 or rank not in RANKS or not data.get("name")):
                rejected["missing_or_invalid"] += 1
                continue
            if hp < .995 * maxhp:
                rejected["first_hit_not_full"] += 1
                continue
            rows.append({"name": data["name"].strip(), "level": int(lev),
                         "rank": RANKS[rank], "hp": maxhp, "unit": uid,
                         "player_level": event["level"], "zone": event["zone"],
                         "depth": event["depth"], "session": event["session"]})
        return rows, {"event_id_through": high, "first_damaged_units": len(seen),
                      "rejected": dict(rejected), "winner": winner[0] if winner else None}
    finally:
        db.close()


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def paired(normal, nightmare):
    groups = [defaultdict(list), defaultdict(list)]
    for source, group in zip((normal, nightmare), groups):
        for r in source:
            group[(r["name"].casefold(), r["level"], r["rank"])].append(r["hp"])
    result = []
    for name, level, rank in sorted(groups[0].keys() & groups[1].keys(), key=lambda k: (k[2], k[1], k[0])):
        key = (name, level, rank)
        a, b = groups[0][key], groups[1][key]
        am, bm = statistics.median(a), statistics.median(b)
        result.append({"name": name, "enemy_level": level, "rank": rank,
                       "normal_n": len(a), "normal_median_hp": round(am, 4),
                       "nightmare_n": len(b), "nightmare_median_hp": round(bm, 4),
                       "nightmare_normal_ratio": round(bm / am, 7)})
    return result


def band_rows(normal, nightmare, key, maximum):
    result = []
    for rank in RANK_ORDER:
        for lo in range(1, maximum + 1, 10):
            hi = lo + 9
            row = {"rank": rank, "level_from": lo, "level_to": hi}
            for label, source in (("normal", normal), ("nightmare", nightmare)):
                sample = [r for r in source if r["rank"] == rank and
                          isinstance(r.get(key), int) and lo <= r[key] <= hi]
                hp = summary([r["hp"] for r in sample])
                enemy_levels = summary([r["level"] for r in sample])
                row.update({f"{label}_n": len(sample),
                            f"{label}_hp_p25": round(hp["p25"], 3) if hp else "",
                            f"{label}_hp_median": round(hp["median"], 3) if hp else "",
                            f"{label}_hp_p75": round(hp["p75"], 3) if hp else "",
                            f"{label}_enemy_level_median": enemy_levels["median"] if hp else ""})
            if row["normal_n"] or row["nightmare_n"]:
                result.append(row)
    return result


def paired_bands(pairs):
    result = []
    for rank in RANK_ORDER:
        for lo in range(1, 101, 10):
            ratios = [r["nightmare_normal_ratio"] for r in pairs
                      if r["rank"] == rank and lo <= r["enemy_level"] <= lo + 9]
            s = summary(ratios)
            if s:
                result.append({"rank": rank, "level_from": lo, "level_to": lo + 9,
                               "matched_groups": s["n"], "ratio_p25": round(s["p25"], 6),
                               "ratio_median": round(s["median"], 6),
                               "ratio_p75": round(s["p75"], 6)})
    return result


def chart(path, bands, matched):
    # Standalone PNG requires only Pillow and the system Chinese font.
    regular = "C:/Windows/Fonts/msyh.ttc"
    bold = "C:/Windows/Fonts/msyhbd.ttc"
    if not Path(regular).exists() or not Path(bold).exists():
        raise FileNotFoundError("Microsoft YaHei fonts are required for the Chinese chart")
    ftitle = ImageFont.truetype(bold, 37)
    fhead = ImageFont.truetype(bold, 25)
    ftext = ImageFont.truetype(regular, 20)
    fsmall = ImageFont.truetype(regular, 17)
    img = Image.new("RGB", (2000, 950), "#ffffff")
    d = ImageDraw.Draw(img)
    ink, muted, grid, blue, orange = "#1b2735", "#66788b", "#dce4eb", "#2473ad", "#d47b24"
    d.text((75, 35), "敌人生命值：普通与噩梦的成长对照", fill=ink, font=ftitle)
    d.text((76, 96), "仅普通位阶敌人。普通档取原版瞄准面板，噩梦档取原版 AI 分支首次受击前的近满血记录。", fill=muted, font=ftext)
    d.text((76, 125), "左图混合不同怪物种类；右图按同名、同等级、同位阶配对", fill=muted, font=ftext)
    d.text((75, 184), "① 不同敌人等级的生命值中位数", fill=ink, font=fhead)
    d.text((75, 220), "每 10 级一组；两档各至少 10 条才显示", fill=muted, font=fsmall)
    d.text((1080, 184), "② 同类同级配对：噩梦 ÷ 普通", fill=ink, font=fhead)
    d.text((1080, 220), "点为组间中位数，竖线为 P25～P75；并非置信区间", fill=muted, font=fsmall)

    x0, x1, y0, y1 = 140, 980, 295, 735
    data = {r["level_from"]: r for r in bands if r["rank"] == "normal" and r["level_from"] <= 71}
    valid = {lo: r for lo, r in data.items() if r["normal_n"] >= 10 and r["nightmare_n"] >= 10}
    max_hp = max((max(float(r["normal_hp_median"]), float(r["nightmare_hp_median"])) for r in valid.values()), default=1000)
    step = max(100, math.ceil(max_hp / 4 / 100) * 100)
    ymax = step * math.ceil(max_hp / step)
    for v in range(0, int(ymax) + 1, int(step)):
        y = y1 - v / ymax * (y1 - y0)
        d.line((x0, y, x1, y), fill=grid, width=2)
        d.text((x0 - 13, y), f"{v}", fill=muted, font=fsmall, anchor="rm")
    d.line((x0, y0, x0, y1), fill=muted, width=2)
    d.line((x0, y1, x1, y1), fill=muted, width=2)
    for i in range(8):
        x = x0 + i * (x1 - x0) / 7
        d.text((x, y1 + 18), f"{i*10+1}–{i*10+10}", fill=muted, font=fsmall, anchor="mt")
    for label, color in (("normal", blue), ("nightmare", orange)):
        previous = None
        for i in range(8):
            r = valid.get(i * 10 + 1)
            if not r:
                previous = None
                continue
            value = float(r[f"{label}_hp_median"])
            x = x0 + i * (x1 - x0) / 7
            y = y1 - value / ymax * (y1 - y0)
            if previous:
                d.line((*previous, x, y), fill=color, width=4)
            d.ellipse((x-6, y-6, x+6, y+6), fill=color)
            previous = (x, y)
    d.line((155, 265, 190, 265), fill=blue, width=5)
    d.text((199, 253), "普通难度", fill=ink, font=fsmall)
    d.line((320, 265, 355, 265), fill=orange, width=5)
    d.text((364, 253), "噩梦难度", fill=ink, font=fsmall)
    d.text(((x0+x1)/2, 790), "敌人等级", fill=muted, font=ftext, anchor="mm")

    x0, x1, y0, y1 = 1160, 1905, 295, 735
    md = {r["level_from"]: r for r in matched if r["rank"] == "normal" and r["matched_groups"] >= 3 and r["level_from"] <= 41}
    lo_y = min(.8, min((r["ratio_p25"] for r in md.values()), default=.8) - .05)
    hi_y = max(1.2, max((r["ratio_p75"] for r in md.values()), default=1.2) + .05)
    lo_y, hi_y = math.floor(lo_y*10)/10, math.ceil(hi_y*10)/10
    def scale(v): return y1 - (v-lo_y)/(hi_y-lo_y)*(y1-y0)
    for j in range(round(lo_y*10), round(hi_y*10)+1):
        v = j / 10
        y = scale(v)
        d.line((x0, y, x1, y), fill="#abb9c5" if j == 10 else grid, width=3 if j == 10 else 2)
        d.text((x0 - 13, y), f"{v:.0%}", fill=muted, font=fsmall, anchor="rm")
    d.line((x0, y0, x0, y1), fill=muted, width=2)
    d.line((x0, y1, x1, y1), fill=muted, width=2)
    previous = None
    for i in range(5):
        x = x0 + (i + .5) * (x1 - x0) / 5
        d.text((x, y1 + 18), f"{i*10+1}–{i*10+10}", fill=muted, font=fsmall, anchor="mt")
        r = md.get(i*10+1)
        if not r:
            previous = None
            continue
        top, mid, bottom = scale(r["ratio_p75"]), scale(r["ratio_median"]), scale(r["ratio_p25"])
        d.line((x, top, x, bottom), fill=orange, width=5)
        d.line((x-10, top, x+10, top), fill=orange, width=3)
        d.line((x-10, bottom, x+10, bottom), fill=orange, width=3)
        if previous:
            d.line((*previous, x, mid), fill=blue, width=3)
        d.ellipse((x-7, mid-7, x+7, mid+7), fill=blue)
        d.text((x, y1 + 49), f"n={r['matched_groups']}", fill=muted, font=fsmall, anchor="mt")
        previous = (x, mid)
    d.text(((x0+x1)/2, 815), "敌人等级（n 为配对组数）", fill=muted, font=ftext, anchor="mm")
    d.line((75, 860, 1925, 860), fill=grid, width=2)
    d.text((75, 882), "两局均基于 1.7.6 原版战斗规则。路线与采样方式不同，血量差异不能单独归因于难度。", fill=muted, font=ftext)
    img.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--normal", type=Path, default=ROOT / "docs/vanilla/2026-12-18-linden/enemy-observations.csv")
    ap.add_argument("--database", type=Path, default=ROOT / ".win/ai/nightmare-rowan/battle.sqlite3")
    ap.add_argument("--run", default=RUN)
    ap.add_argument("--output", type=Path, default=ROOT / "docs/overhaul/2026-12-20-enemy-hp-growth")
    args = ap.parse_args()
    normal = read_normal(args.normal)
    nightmare, meta = read_nightmare(args.database, args.run)
    pairs = paired(normal, nightmare)
    level_bands = band_rows(normal, nightmare, "level", 100)
    player_bands = band_rows(normal, nightmare, "player_level", 50)
    paired_levels = paired_bands(pairs)
    args.output.mkdir(parents=True, exist_ok=True)
    pair_fields = ("name", "enemy_level", "rank", "normal_n", "normal_median_hp", "nightmare_n", "nightmare_median_hp", "nightmare_normal_ratio")
    band_fields = ("rank", "level_from", "level_to", "normal_n", "normal_enemy_level_median", "normal_hp_p25", "normal_hp_median", "normal_hp_p75", "nightmare_n", "nightmare_enemy_level_median", "nightmare_hp_p25", "nightmare_hp_median", "nightmare_hp_p75")
    matched_fields = ("rank", "level_from", "level_to", "matched_groups", "ratio_p25", "ratio_median", "ratio_p75")
    write_csv(args.output / "same-level-pairs.csv", pairs, pair_fields)
    write_csv(args.output / "enemy-level-bins.csv", level_bands, band_fields)
    write_csv(args.output / "player-level-bins.csv", player_bands, band_fields)
    write_csv(args.output / "matched-ratio-bins.csv", paired_levels, matched_fields)
    chart(args.output / "hp-growth.png", level_bands, paired_levels)
    rank_summary = {}
    for rank in RANK_ORDER:
        selected = [r for r in pairs if r["rank"] == rank]
        if selected:
            rank_summary[rank] = {"matched_groups": len(selected),
                                  "names": len({r['name'] for r in selected}),
                                  "normal_samples": sum(r["normal_n"] for r in selected),
                                  "nightmare_samples": sum(r["nightmare_n"] for r in selected),
                                  "ratio": summary([r["nightmare_normal_ratio"] for r in selected])}
    result = {"run": args.run, **meta, "normal_observations": len(normal), "nightmare_observations": len(nightmare),
              "normal_ranks": dict(Counter(r["rank"] for r in normal)),
              "nightmare_ranks": dict(Counter(r["rank"] for r in nightmare)),
              "matched": rank_summary}
    (args.output / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
