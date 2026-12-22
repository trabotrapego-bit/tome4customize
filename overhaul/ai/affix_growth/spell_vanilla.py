"""Read the selected 1.7.6 formulas in LuaJIT at the same reference power.

Use original/ read-only. Only isolated numeric functions are evaluated, without
starting a vanilla game. The archived CSV keeps normal report builds offline.
"""
import csv
import re
import subprocess
from pathlib import Path

import numpy as np

from budget import ROOT, DEST
from forecast import write
from spell_bench import CASES, ROTATIONS

ORIGINAL=ROOT/'original/lua-1.7.6/game/modules/tome'
ARCHIVE='vanilla-1.7.6-spell-reference.csv'
BOMBS={'T_THROW_BOMB','T_SHOCKWAVE_BOMB'}
# Expected direct damage in a single target, not the upper endpoint.
FACTORS={'T_LIGHTNING':2/3,'T_CHAIN_LIGHTNING':5/6,'T_SHOCK':2/3,
         'T_TWILIGHT_SURGE':2,'T_THUNDERCLAP':2}
INLINE={'T_SOUL_ROT','T_DARKFIRE','T_BLOOD_SPRAY','T_DRAIN'}


def read(path):
    return (ORIGINAL/path).read_text(encoding='utf8')


def extract(row):
    i=row['id']
    body=read(row['source'])
    block,=[s.split('\n}')[0] for s in re.split(r'(?m)^newTalent\s*\{',body)
            if 'name = "'+row['en']+'"' in s]
    if i in INLINE:
        # Blood Spray's first invocation is the hit. The disease is a separate effect.
        call=re.search(r'self:combatTalentSpellDamage\(t,\s*\d+,\s*\d+\)',block)[0]
        return 'function(self,t) return '+call+' end'
    key='computeDamage' if i in BOMBS else 'getDamage'
    return re.search(r'(?ms)^\t'+key+r'\s*=\s*(function\(self, t.*?end),[ \t]*$',block)[1]


def run_lua(d,skills,exe):
    combat=read('class/interface/Combat.lua')
    chrono=read('data/talents/chronomancy/chronomancer.lua')
    gems=read('data/general/objects/gem.lua')
    pairs=re.findall(r'(?m)^newGem\([^\n]+?,\s*([1-5]),\s*(\d+),\s*$',gems)
    assert len(pairs)==gems.count('\nnewGem(')
    powers=dict(pairs)
    assert len(set(pairs))==5 and len(powers)==5
    script=['''local _M={level=50}
local DamageType={PHYSICAL='PHYSICAL',SPELLKNOCKBACK='SPELLKNOCKBACK'}
local util={bound=function(x,l,h) return math.max(l,math.min(h,x)) end}
function _M:getTalentLevel() return self.L end
function _M:combatSpellpower(mod) return self.P*(mod or 1) end
function _M:getParadox() return 300 end
function _M:isTalentActive() return nil end
function _M:attr() return nil end''']
    for name in ('rescaleDamage','combatTalentSpellDamage','combatTalentScale'):
        script.append(re.search(r'(?ms)^function _M:'+name+r'\(.*?^end\b',combat)[0])
    for name in ('getParadoxModifier','getParadoxSpellpower'):
        script.append(re.search(r'(?ms)^'+name+r'\s*=\s*function.*?^end\b',chrono)[0])
    # Run the original passive against the grid counts from native projection.
    bombs=read('data/talents/spells/explosives.lua')
    passive=bombs.split('name = "Explosion Expert",')[1].split('\n\tinfo =')[0]
    script.extend(['function _M:getTalentLevelRaw() return 5 end',
                   'local expert={'+passive[passive.index('getRadius ='):]+ '}',
                   'assert(expert.getRadius(_M,expert)==6)',
                   'local function checkArea(n,ratio) local v=expert.minmax(_M,expert,n) '
                   'assert(math.abs(1+v-ratio)<1e-10) end'])
    # minmax includes a diagnostic print in 1.7.6. Keep the TSV stream clean.
    script.append('local emit=print;print=function() end')
    for (shape,i,gem),(n,ratio,_) in sorted(d.terrain.items()):
        if i=='T_THROW_BOMB':
            script.append(f'checkArea({n},{ratio})')
    script.append('print=emit')
    script.append('local curves={}')
    for i,row in sorted(skills.items()):
        script.append(f"curves.{i}="+extract(row))
    script.append('local levels={'+','.join(map(str,d.tl))+'}')
    script.append('local gems={'+','.join(powers[str(t)] for t in range(1,6))+'}')
    script.append(r'''
for _,l in ipairs(levels) do
    _M.L=l
    local power=l<=1.3 and 20+10*l/1.3 or l<=3.9 and 30+(l-1.3)*11 or 58.6+8*(l-3.9)
    for id,f in pairs(curves) do
        local bomb=id=="T_THROW_BOMB" or id=="T_SHOCKWAVE_BOMB"
        for k=1,bomb and 5 or 1 do
            local ammo={alchemist_power=gems[k],alchemist_bomb={}}
            local function value(p,g)
                _M.P=p
                ammo.alchemist_bomb.power=g
                local v=f(_M,{id=id},ammo)
                return v
            end
            print(id,l,k,power,value(power,0),value(power,bomb and k*5 or 0),value(79.4,0))
        end
    end
end''')
    # The Windows doc-luajit build supports inline chunks. No game files are changed.
    res=subprocess.run([str(Path(exe).resolve()),'-joff','-e','\n'.join(script)],
                       text=True,capture_output=True,encoding='utf8')
    if res.returncode:
        raise RuntimeError(f'LuaJIT exit {res.returncode}: {res.stderr or res.stdout[:240]}')
    values=[]
    for line in res.stdout.splitlines():
        i,l,k,p,a,b,c=line.split()
        values.append([i,float(l),int(k),float(p),*[float(x)*FACTORS.get(i,1) for x in (a,b,c)]])
    write(ARCHIVE,'id effective_level tier reference_power damage with_power at_common_79_4'.split(),sorted(values))


def reference_table(d,rows,exe):
    ids={'T_'+s for s,_ in CASES.values()}|{'T_'+s for p in ROTATIONS.values() for s in p.split()}
    skills={v['id']:v for v in rows if v['id'] in ids and v['role'] in ('直击','条件伤害')}
    assert set(skills)==ids
    if exe:
        run_lua(d,skills,exe)
    with (DEST/ARCHIVE).open(encoding='utf-8-sig') as f:
        records=list(csv.DictReader(f))
    old={(r['id'],float(r['effective_level']),int(r['tier'])):
         tuple(float(r[k]) for k in ('damage','with_power','at_common_79_4')) for r in records}
    assert len(old)==len(records)==(len(ids)+8)*len(d.tl)
    for (i,l,k),(v,s,_) in old.items():
        if i in BOMBS:
            plain=d.at(d.bombs[i,k],l)
            np.testing.assert_allclose([plain,plain*(1+k*.05)],[v,s],rtol=1e-11)
    print('Vanilla 1.7.6',len(ids),'spells,',len(records),'skill/level/tier rows')
    return old
