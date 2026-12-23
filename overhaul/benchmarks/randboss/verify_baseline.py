#!/usr/bin/env python3
"""Verify fixed 400-boss benchmark trace equality before comparing timings."""
import argparse
import json
from pathlib import Path
import sys

EXPECTED_GAME = "4d8a4823cacc22a02711ba622f1f67b39b5d2765bb60ea31fa3e6f7da40d929c"
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("inputs", type=Path, nargs="+", help="comparison.json files or containing run directories")
p.add_argument("--ticks", type=int, default=120)
p.add_argument("--fixture-sha", default=EXPECTED_GAME, help="expected game.teag SHA256 (default: historical fixture)")
p.add_argument("--minimum-survivors", type=int, default=0, help="require at least this many bosses alive at every traced tick")
p.add_argument("--output", type=Path)
p.add_argument("--reference", type=Path, help="optional prior golden prefix JSON")
a = p.parse_args()
runs, problems, manifests = [], [], []
for arg in a.inputs:
    path = arg / "comparison.json" if arg.is_dir() else arg
    data = json.loads(path.read_text())
    hashes = json.loads((path.parent / "source-hashes.json").read_text())
    # Windows and Linux use different save-root prefixes but share fixture bytes.
    normalized = {k.replace("\\", "/").split("/4.0/", 1)[-1]: v for k,v in hashes.items()}
    manifests.append(normalized)
    if normalized.get("tome/save/arenaobserver/game.teag") != a.fixture_sha:
        problems.append(f"{path.parent.name}: wrong source fixture SHA256")
    if not data.get("save_bytes_identical"):
        problems.append(f"{path.parent.name}: source save changed")
    for i, run in enumerate(data["runs"], 1):
        label = f"{path.parent.name}/run-{i}"
        run["label"] = label
        trace_path = path.parent / f"run-{i}-{run.get('density')}" / "trace.tsv"
        if trace_path.is_file():
            ready = [line.split("\t") for line in trace_path.read_text().splitlines() if line.startswith("VIEW_READY\t")]
            if len(ready) != 1 or ready[0][1:3] != ["540", "540"]:
                problems.append(f"{label}: arena visibility/viewport is not 540/540")
        else:
            problems.append(f"{label}: missing viewport evidence")
        if [int(row[0]) for row in run["trace"]] != list(range(a.ticks + 1)):
            problems.append(f"{label}: missing/duplicate ticks")
        if any(int(row[3]) < a.minimum_survivors for row in run["trace"]):
            problems.append(f"{label}: survivor floor violated")
        if int(run["timing"]["ticks"]) != a.ticks:
            problems.append(f"{label}: unexpected timed tick count")
        initial = run["initial"]
        if int(initial[0]) != 400 or int(initial[1]) != 0 or int(initial[5]) != 159600:
            problems.append(f"{label}: wrong start conditions")
        runs.append(run)
if not runs:
    problems.append("no runs")
elif len(runs) < 2:
    problems.append("need at least two runs")
if manifests and any(m != manifests[0] for m in manifests):
    problems.append("source manifest differences")
if runs:
    first = runs[0]
    for run in runs[1:]:
        if run["initial"] != first["initial"]:
            problems.append(f'{run["label"]}: initial state mismatch')
        if run["trace"] != first["trace"]:
            for i, (x, y) in enumerate(zip(first["trace"],run["trace"])):
                if x != y:
                    problems.append(f'{run["label"]}: first unequal tick {i}: reference={x} actual={y}')
                    break
            else:
                problems.append(f'{run["label"]}: trace lengths differ')
if a.reference:
    golden=json.loads(a.reference.read_text())
    if golden["fixture_game_sha256"] != a.fixture_sha or int(golden["ticks"]) != a.ticks:
        problems.append("golden fixture or tick count mismatch")
    for run in runs:
        if run["initial"] != golden["initial"] or run["trace"] != golden["trace"]:
            problems.append(f'{run["label"]}: differs from golden reference')
report = {
    "fixture_game_sha256": a.fixture_sha,
    "ticks_expected": a.ticks,
    "full_rounds": a.ticks / 10,
    "validated": not problems,
    "problems": problems,
    "runs": [{"label": r["label"], "density": r.get("density"), "render_mode": r.get("render_mode"),
              "last_trace": r["trace"][-1] if r["trace"] else None, "timing":r["timing"],
              "render_stats":r.get("render_stats", {})} for r in runs],
}
if a.output:
    a.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
print(json.dumps(report, indent=2, ensure_ascii=False))
sys.exit(0 if report["validated"] else 1)
