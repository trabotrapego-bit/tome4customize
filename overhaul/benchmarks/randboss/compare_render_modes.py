"""Summarize a same-save rendering comparison.json, only compare matched traces."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("comparison",type=Path);a=p.parse_args()
r=json.loads(a.comparison.read_text());runs=r["runs"]
base=next((v for v in runs if v.get("render_mode")=="legacy"),None)
if not base or not r["save_bytes_identical"] or not r["initial_state_equal"]:
    raise SystemExit("No matching legacy fixture")
print("mode\tdensity\tmatched_ticks\tlogic_s\tdisplay_s\twall_s\twall_change_pct\tdisplay_change_pct")
for v in runs:
    prefix=-1
    for x,y in zip(base["trace"],v["trace"]):
        if x!=y:break
        prefix=int(x[0])
    t,t0=v["timing"],base["timing"]
    matched=prefix==t["ticks"]==t0["ticks"] and v["density"]==base["density"] and t["frames"]==t0["frames"]
    vals=(v.get("render_mode"),v["density"],prefix,t["logic_ms"]/1000,t["display_ms"]/1000,t["wall_ms"]/1000,100*(t["wall_ms"]/t0["wall_ms"]-1) if matched else None,100*(t["display_ms"]/t0["display_ms"]-1) if matched else None)
    print("\t".join("NA" if x is None else f"{x:.3f}" if isinstance(x,float) else str(x) for x in vals))
