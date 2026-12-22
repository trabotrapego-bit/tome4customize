"""Check completed arena traces and print main-thread and worker costs."""
import argparse
from collections import defaultdict
from math import ceil
from pathlib import Path

# Values across buckets are exclusive. A call made during display stays in render.
BUCKETS = {
    'target selection & tactics': 'decision tactics candidates targeting ai_checks find_target',
    'FOV & pathfinding': 'vision path',
    'skills & melee': 'talents melee',
    'projection, terrain & projectiles': 'projection ground projectile',
    'damage & hits': 'offence mitigate damage hit',
    'status & ailments': 'conditions condition_hooks ailments',
    'particle setup': 'particle_init particle_image particle_shader particle_native',
    'messages & flying text': 'messages log flyers log_layout',
    'particle list maintenance': 'particle_lists',
    'particle drawing': 'particle_draw',
    'map drawing': 'map map_tiles overlay',
    'interface': 'hud minimap tooltip',
    'other assets': 'image shader',
    'actor & map maintenance': 'move upkeep death map_update',
    'other': 'other',
}
LOOKUP = {key: title for title, keys in BUCKETS.items() for key in keys.split()}


def percentile(values, percent):
    return sorted(values)[ceil(len(values)*percent/100)-1] if values else 0


def summarize(path, verbose=False, by_round=False):
    tags = defaultdict(list)
    for line in path.read_text(encoding="utf8").splitlines():
        tag, *fields = line.split('\t')
        tags[tag].append(fields)
    assert tags['DONE'] and not tags['FAIL'], f'Incomplete battle in {path}'
    ready, = tags['READY']
    n, classes, skills, pairs = map(int, ready[:4])
    assert n == len(tags['BOSS']) and pairs == n*(n-1)
    assert len(set(row[1] for row in tags['BOSS'])) == n
    assert all(row[6] == '50' and float(row[7]) == 3.2 for row in tags['BOSS'])
    rounds = [list(map(float, row)) for row in tags['ROUND']]
    last = len(rounds)
    wall, swap, main, process, skipped, nf, ns = map(float, tags['SUMMARY'][0])
    assert last*10 == int(tags['DONE'][0][0])
    steps = [float(r[2]) for r in tags['STEP']]
    frames = [float(r[2]) for r in tags['FRAME']]
    gaps = [float(r[3]) for r in tags['FRAME'] if float(r[3]) > 0]
    assert len(steps) == ns and len(frames) == nf
    sim, draw = sum(steps), sum(frames)
    costs = defaultdict(dict)
    for r, key, ms, calls in tags['COST']:
        costs[int(r)][key] = float(ms), int(calls)
    for category, amount in [('simulation',sim), ('render',draw)]:
        timed = sum(ms for k,(ms,_) in costs[last].items() if k.startswith(category+'/'))
        assert abs(amount - timed) < max(5,amount*.01), (path, category, amount, timed)
    def share(x):
        return f'{x:8.1f} ms {x*100/wall:5.1f}%'
    print(f'\n{path.parent.parent.name}   {n} bosses   {classes} classes   {skills} skills   {pairs} pairs   spawn {float(ready[4])/1000:.2f}s')
    print(f'{last} rounds in {wall/1000:.3f}s   alive {rounds[-1][1]:.0f}   {nf:.0f} frames   {nf*1000/wall:.2f} FPS   {ns:.0f} steps')
    print(f'logic {share(sim)}   render {share(draw)}   swap {swap:.2f} ms   residual {wall-sim-draw-swap:.2f} ms   excluded {skipped:.1f} ms')
    print(f'p95 / max (ms):  tick {percentile(steps,95):.1f} / {max(steps):.1f}   draw {percentile(frames,95):.1f} / {max(frames,default=0):.1f}   frame gap {percentile(gaps,95):.1f} / {max(gaps,default=0):.1f}')
    print(f'CPU total {process:.1f} ms   main {main:.1f} ms ({100*main/wall:.1f}% of wall)')
    if tags['WORKERS']:
        _, cpu, add, drawlock, free, found, workers = map(float, tags['WORKERS'][-1])
        assert found == workers and workers > 0, f'Thread counters unavailable in {path}'
        print(f'CPU particles {cpu:.1f} ms ({cpu/process*100:.1f}% of process, {workers:.0f} threads)   lock calls (ms) add {add:.2f}, draw {drawlock:.2f}, free {free:.2f}')
    if by_round:
        print('round alive actors projectile particles   wall(ms) logic(ms) draw(ms) frames')
        prev = [0]*len(rounds[0])
        for i,row in enumerate(rounds,1):
            def delta(group):
                def total(r):
                    return sum(v[0] for k,v in costs[r].items() if k.startswith(group+'/'))
                return total(i)-total(i-1)
            print(' '.join(f'{x:5.0f}' for x in row[:5]),f'   {row[6]-prev[6]:9.1f} {delta("simulation"):9.1f} {delta("render"):8.1f} {row[5]-prev[5]:5.0f}')
            prev = row
    if len(costs[last])>2:
        groups = defaultdict(float)
        for key,(ms,_) in costs[last].items():
            groups[LOOKUP[key.split('/')[1]]] += ms
        for label,ms in sorted(groups.items(),key=lambda item:-item[1]):
            print(f'{label:35} {share(ms)}')
    if verbose:
        for key,(ms,calls) in sorted(costs[last].items(),key=lambda item:-item[1][0]):
            print(f'  {key:33} {share(ms)} {calls:8d} calls')
    for root in ('simulation','render'):
        peak = sorted((r for r in tags['PEAK'] if r[0]==root),key=lambda r:-float(r[4]))
        if not peak:
            continue
        _,tick,duration,_,_ = peak[0]
        assert abs(sum(float(r[4]) for r in peak)-float(duration)) < 1
        print(f'Slowest {root} at tick {tick}: {float(duration):.1f} ms')
        for _,_,_,key,ms in peak[:6]:
            print(f'  {key:33} {float(ms):8.1f} ms {100*float(ms)/float(duration):5.1f}%')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('traces', type=Path, nargs='+', help='Benchmark root, battle directory or measurements.tsv')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--rounds', action='store_true')
    args = ap.parse_args()
    for trace in args.traces:
        paths = sorted(trace.rglob('measurements.tsv')) if trace.is_dir() else [trace]
        if not paths:
            ap.error(f'No traces in {trace}')
        for path in paths:
            summarize(path,args.verbose,args.rounds)
