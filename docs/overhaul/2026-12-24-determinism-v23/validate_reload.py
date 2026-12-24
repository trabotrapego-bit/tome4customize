"""Independent offline comparison of v23 evidence, including actual checkpoint boundary."""
import json
from pathlib import Path
import hashlib
D=Path(__file__).resolve().parent
def load(k):
    return json.loads((D/(k+'-comparison.json')).read_text())['runs'][0]
def rows(k,marker):
    return [l.split('\t')[2:] for l in (D/(k+'-evidence.log')).read_text().splitlines() if l.startswith('@@FIXTURE\t'+marker+'\t')]
a,b,c=load('100'),load('25'),load('reload60')
assert a['initial']==b['initial']
assert a['trace']==b['trace']
assert [int(x[0]) for x in a['trace']]==list(range(121))
assert [int(x[0]) for x in c['trace']]==list(range(61))
assert all(int(x[3])==400 for r in (a,b,c) for x in r['trace'])
assert [x[1:] for x in a['trace'][61:]]==[x[1:] for x in c['trace'][1:]]
s=rows('100','V16_REAL_SAVE'); r=rows('reload60','V16_RELOAD_INITIAL')
assert len(s)==len(r)==1 and s[0][:3]==r[0][:3] and s[0][0]=='60' and s[0][3:]==['RNG_state_unchanged','after_previous_tick_end_callbacks']
assert c['trace'][0][2:]==r[0][2:] and c['initial'][2]==c['initial'][3]==c['trace'][0][1]
assert rows('100','CHECKER_ORDER_PERMUTATIONS')==[['5040','PASS']]
assert rows('100','CHECKER_CHECK')==[['1024','PASS']]
counts=rows('reload60','V16_RELOAD_FIELD_COUNTS')
assert len(counts)==5 and all(row[1]==row[2] and row[3]=='0' for row in counts)
assert ['reload','472','35754','0','0'] in rows('reload60','V17_FOV')
assert rows('100','DISPLAY_RNG_CHECKED')==[['122','unchanged']]
assert rows('25','DISPLAY_RNG_CHECKED')==[['120','unchanged']]
assert rows('reload60','DISPLAY_RNG_CHECKED')==[['60','unchanged']]
def rng(k):
    return [l.split('\t')[3:] for l in (D/(k+'-rng.tsv')).read_text().splitlines()]
assert len(rng('100'))==2435 and rng('100')==rng('reload60')
old=json.loads((D/'golden-balanced-v17-120.json').read_text())
diff=[int(x[0]) for x,y in zip(a['trace'],old['trace']) if x!=y]
assert diff and diff[0]==49
assert all(x[2]==y[2] for x,y in zip(a['trace'],old['trace']))
report=dict(validated=True,old_first_state_difference=diff[0],old_rng_states_identical=True,full_density_trace_equal=True,full_trace_rows=121,physical_reload_ticks_equal=60,checkpoint_boundary=s[0][:3],checkpoint_field_counts=counts,exact_rng_calls_tick78=2435,all_bosses_survived=400,final=a['trace'][-1],timings={k:r['timing'] for k,r in [('100',a),('25',b),('reload60',c)]})
(D/'reload-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
