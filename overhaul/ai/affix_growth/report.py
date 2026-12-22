"""Build a local, offline report from forecast.py and catalog.py output."""
from collections import defaultdict
from html import escape
import csv
import json
from pathlib import Path
from forecast import DEST, STAGES, HP, read, params


def data(name):
    with (DEST/(name+".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def compact(s):
    return ", ".join(k+" "+f"{v:g}" for k,v in params(s).items())


def attunement():
    rows = []
    for r in data("poe2-v2-staff-themes-growth"):
        name = f'{r["level"]} 级 · {r["stage"]}' if r["level"]!="50" else "50 级 · 技能满投"
        hits = "".join(f"<td>{float(r[k]):.2f}</td>" for k in ("old_more","same_gear_more","reselected_more"))
        rows.append(f'<tr><td>{escape(name)}</td>{hits}<td>{float(r["reselected_change_pct"]):+.2f}%</td></tr>')
    return "\n".join(rows)


def report():
    results=defaultdict(dict)
    for r in data("metrics"):
        key = "/".join(r[x] for x in ("build","route","mode","stage"))
        results[key][r["stat"]]=[round(float(r[k]),3) for k in ("p10","median","p90")]
    for r in data("growth"):
        key = "/".join(r[x] for x in ("build","route","mode","stage"))
        if r["target"]:
            results[key]["target"] = int(r["target"])
            results[key]["reach"] = round(float(r["reach_pct"]),2)
    catalog = []
    for r in data("catalog"):
        kind = r["kind"] if r["eligible"]=="1" else "disabled"
        if kind=="ego" and r["greater"]=="1":
            kind="greater"
        value = " · ".join(v for v in [r["wielder"],r["combat"],r["dynamic"]] if v not in ("","{}"))
        catalog.append([r["pool"],kind,r["name"],r["position"],r["rarity"],value])
    pairs = [[r["pool"],r["result"],r["first"],r["second"],r["base"],compact(r["mods"])]
             for r in data("pairs")]
    kits = defaultdict(list)
    for r in data("kits"):
        kits[r["build"]+"/"+r["mode"]+"/"+r["level"]].append(
            [r["slot"],r["name"],compact(r["mods"]),float(r["turn"])])
    sample=sum(r[0]=="item" for r in read(DEST/"rolls.tsv.gz"))
    payload=dict(stages=STAGES,hp=HP,r=results,catalog=catalog,pairs=pairs,kits=kits,sample=sample,
                 draws=int(data("growth")[0]["draws"]))
    if (DEST/"talent-trial.csv").exists():
        payload["trial"]=data("talent-trial")
    if (DEST/"staff-prefix.csv").exists():
        payload["staff"]=data("staff-prefix")
        payload["odds"]=data("staff-odds")
    template=Path(__file__).with_name("report.html").read_text(encoding="utf8")
    packed=json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    template=template.replace("__ATTUNEMENT__",attunement())
    (DEST/"index.html").write_text(template.replace("__DATA__",packed),encoding="utf8")


if __name__=="__main__":
    report()
