"""Audit the actual registered spell trees and their functions, not preview profiles."""
import argparse
import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from forecast import DEST, talent, write
from spell_components import classify
from spell_bench import compare
from spell_vanilla import reference_table

MODULE = Path(__file__).resolve().parents[2] / 'game/modules/tome'
PROMOTIONS = {
    'spell/thaumaturgy': 'Archmage',
    'celestial/darkside': 'Sun Paladin',
    'celestial/dark-sun': 'Sun Paladin',
    'celestial/dirge': 'Sun Paladin',
}
MODES = dict(activated='主动', sustained='持续', passive='被动')


@lru_cache(None)
def source(path):
    return (MODULE/path).read_text(encoding='utf8').splitlines()


def tr_table():
    result = {}
    for s in source('data/locales/zh_hans.lua'):
        m = re.match(r'^t\("(.*?)", "([^"]+)", "(birth descriptor name|talent type|talent name)"\)',s)
        if m:
            result[m[3],m[1]]=m[2]
    return result


class SpellData:
    def __init__(self, packed):
        d = defaultdict(list)
        with gzip.open(packed, 'rt', encoding='utf8') as f:
            for key,*r in csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE):
                d[key].append(r)
        assert d["DONE"]==[[]]
        self.trees={r[0]:r for r in d['tree'] if r[2]=='1'}
        self.cls=defaultdict(dict)
        self.owners=defaultdict(dict)
        self.status={}
        for c,tt,key,on,m,_ in d['classTree']:
            if tt not in self.trees:
                continue
            self.cls[c][tt]=self.owners[tt][c]=round(1+float(m),3)
            self.status[c,tt]='额外解锁' if key.startswith('unlock') else ('开放' if on=='1' else '锁定')
        for tt,c in PROMOTIONS.items():
            assert tt not in self.owners and tt in self.trees
            self.owners[tt][c]=1.3
            self.status[c,tt]='职业进阶'
        self.skills={r[1]:r for r in d['talent'] if r[0] in self.owners}
        assert len(self.cls)==12 and len(self.owners)==97 and len(self.skills)==388
        assert all(r[5:8]==['5','1','0'] for r in self.skills.values())
        assert all(n==4 for n in Counter(r[0] for r in self.skills.values()).values())
        self.tl=np.array(d['levels'][0],float)
        self.columns=['L'+str(s) for s in d['levels'][0]]
        self.values={(i,k):np.asarray(v,float) for i,k,*v in d['value'] if i in self.skills}
        self.funcs=defaultdict(dict)
        for i,k,file,a,b in d['source']:
            if i in self.skills and file.startswith('@/data/talents/'):
                path=file[2:]
                body='\n'.join(s.split('--')[0] for s in source(path)[int(a)-1:int(b)])
                self.funcs[i][k]=(path,int(a),int(b),body.strip())
        self.names=tr_table()
        self.audit(d)

    def name(self,i):
        en=self.skills[i][2]
        return self.names.get(('talent name',en),en)

    def category(self,key):
        en=self.trees[key][1]
        return self.names.get(('talent type',en),en)

    def job(self,c):
        return self.names.get(('birth descriptor name',c),c)

    def at(self,curve,level):
        return curve[np.flatnonzero(np.isclose(self.tl,level)).item()]

    def audit(self,d):
        # Independent formula checks at every sampled effective level.
        assert d['probeLevel']==[['50']]
        self.bombs={}
        assert len(d['bombCurve'])==len(self.tl)*10
        for i,high in [('T_THROW_BOMB',150),('T_SHOCKWAVE_BOMB',120)]:
            for tier,power in enumerate((20,35,50,65,70),1):
                sample={float(l):(float(g),float(n),float(s)) for skill,l,k,g,n,s in d['bombCurve']
                        if skill==i and int(k)==tier}
                g,n,s=np.array([sample[l] for l in self.tl]).T
                np.testing.assert_equal(g,power)
                np.testing.assert_allclose(s,n*(1+tier*.05),rtol=1e-11)
                self.bombs[i,tier]=n
                if tier>1:
                    assert np.all(n>self.bombs[i,tier-1])
        x=np.array(d['checkSpell'],float)
        l=x[:,0]
        np.testing.assert_allclose(np.sort(l),np.sort(self.tl))
        for j,r in enumerate((talent(l,20,230),talent(l,20,230),talent(l,15,150),.6+np.sqrt(l/5)),1):
            np.testing.assert_allclose(x[:,j],r,rtol=1e-11)
        sample=np.array(d['checkOther'],float)
        l,p,g,pdx,bomb,repulse,duration=sample.T
        assert len(l)==3*len(self.tl)
        base=np.array([self.at(self.bombs['T_THROW_BOMB',1],lv) for lv in l])
        np.testing.assert_allclose(bomb,base*(1+g/100),rtol=1e-11)
        np.testing.assert_allclose(repulse,talent(l,20,210),rtol=1e-11)
        np.testing.assert_equal(duration,np.where(pdx==150,2,np.where(pdx==300,4,6)))
        write('spell-checks.csv','level spellpower_and_gem_power bomb_pct paradox bomb repulse attenuate_turns'.split(),sample)
        assert len(d['bomb'])==10 and len(d['bombHit'])==4
        for n,skill,count,expected,actual in d['bombHit']:
            np.testing.assert_allclose(float(expected),float(actual),rtol=1e-10)
        tiers=[]
        for i,tier,name,base,plain,gem,preview in d['bomb']:
            first=self.at(self.bombs[i,1],6.5)
            top=self.at(self.bombs[i,int(tier)],6.5)
            step=top/first
            g=1+int(tier)*.05
            np.testing.assert_allclose([float(base),float(plain),float(gem),float(preview)],
                [first,top,top*g,(first+20)*step*g*1.5*1.1],rtol=1e-11)
            tiers.append([i,tier,name,base,plain,gem,preview,100*(step-1)])
        write('bomb-tiers.csv','skill tier gem before tier_only with_power stacked_preview tier_more_pct'.split(),tiers)
        write('bomb-hits.csv','case skill ammo expected actual'.split(),d['bombHit'])
        assert len(d['bombTree'])==1 and d['bombTree'][0][:7]==['50','5','5','5','5','6','2']
        self.terrain={}
        assert len(d['bombTerrain'])==16
        for shape,i,name,n,more,expected,actual in d['bombTerrain']:
            n=int(n)
            assert name in ('DIAMOND','MOONSTONE')
            expert=np.log10(max(1,13**1.94-n)) if i=='T_THROW_BOMB' else 0.
            pred=self.at(self.bombs[i,5],6.5)*(1.25 if name=='DIAMOND' else 1)*(1+expert)
            np.testing.assert_allclose([float(more),float(expected),float(actual)],[100*expert,pred,pred],atol=1e-8)
            self.terrain[shape,i,name]=(n,1+expert,float(actual))
        assert len(self.terrain)==16
        errors=[r for r in d['skip'] if r[0] in self.skills]
        assert {k for i,k,e in errors} == {'getTargetDiseases','getTurnsByRank'}
        print('Registry',len(self.cls), len(self.owners),len(self.skills), 'getters',len(self.values),'need target',len(errors))
        print('Checks',len(x),'effective levels,',len(sample),'bomb and paradox comparisons')
        rows=[]
        simple_count=0
        for (i,k),v in sorted(self.values.items()):
            if k not in self.funcs[i]:
                continue
            path,a,b,body=self.funcs[i][k]
            m=re.fullmatch(r'\w+\s*=\s*function\s*\([^)]*\)\s*return\s+self:combatTalent(SpellDamage|MindDamage|SpellUtility|WeaponDamage)\(t,\s*([\d.]+),\s*([\d.]+)(?:,\s*getParadoxSpellpower\(self,\s*t\))?\)\s*end,?',body)
            if m:
                low,high=map(float,m.groups()[1:])
                expected=low+(high-low)*np.sqrt(self.tl/5) if m[1]=='WeaponDamage' else talent(self.tl,low,high)
                np.testing.assert_allclose(v,expected,rtol=1e-11,err_msg=f'{i} {k}')
                simple_count+=1
            rows.append([i,self.name(i),self.skills[i][0],k,path,a,b,*v])
        print('pure getter cross-checks',simple_count,'exported',len(rows))
        assert len(rows)==len(self.values)
        write('spell-getters.csv',['id','name','tree','function','path','start','end',*self.columns],rows)
        write('spell-trees.csv',['tree','name','class','class_zh','access','mastery','points'],
              [[tt,self.category(tt),c,self.job(c),self.status[c,tt],m,'通用' if self.trees[tt][4]=='1' else '职业']
               for tt,owners in sorted(self.owners.items()) for c,m in sorted(owners.items())])

    def evidence(self,i,k):
        if k not in self.funcs[i]:
            k=next((j for j in ['action','activate','passives','on_learn'] if j in self.funcs[i]),None)
        if k is None:
            k=next(iter(sorted(self.funcs[i])),None)
        if not k:
            assert i=='T_GEM_GOLEM'
            path='data/talents/spells/advanced-golemancy.lua'
            return path,next(n for n,s in enumerate(source(path),1) if 'Gem Golem' in s),0,''
        return self.funcs[i][k]

    def export(self,components):
        data=[]
        for i,t in sorted(self.skills.items(),key=lambda z:(z[1][0],z[1][3],z[0])):
            tt=t[0]
            cs=components.get(i) or [('条件依赖' if i in self.special else '辅助或衍生',None,'','',self.special.get(i,'无独立固定伤害，详见技能定义'))]
            for role,curve,method,formula,note in cs:
                file,line,_,_=self.evidence(i,method)
                vals=[] if curve is None else [round(float(x),5) for x in curve]
                data.append(dict(id=i,name=self.name(i),en=t[2],tree=tt,school=self.category(tt),
                    job='、'.join(self.job(c)+('（进阶）' if tt in PROMOTIONS else '') for c in sorted(self.owners[tt])),
                    mode=MODES[t[4]],cd=t[8] or ('动态' if (i,'cooldown') in self.values else '—'),
                    role=role,expr=formula,note=note,source=file,line=line,values=vals))
        cols=list(data[0])[:-1]
        write('poe2-v2-spell-curves.csv',cols+self.columns,[[*[r[k] for k in cols],*(r['values'] or ['']*len(self.tl))] for r in data])
        print('skills with numeric components',len(components),'components',sum(map(len,components.values())))
        return data

def run(capture=None,vanilla_lua=None):
    path=DEST/'spell-survey.tsv.gz'
    if capture:
        lines=capture.read_bytes().splitlines()
        assert lines[-1]==b'DONE'
        # The engine's Lua table iteration order has no semantic meaning.
        path.write_bytes(gzip.compress(b'\n'.join(sorted(lines[:-1])+[b'DONE',b'']),mtime=0))
    d=SpellData(path)
    components=classify(d)
    spells=d.export(components)
    d.original=reference_table(d,spells,vanilla_lua)
    benches=compare(d,components)
    page=Path(__file__).with_name("spell_curves.html")
    payload=dict(levels=d.tl.tolist(),spells=spells,**benches)
    if page.is_file():
        packed=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
        (DEST/'poe2-v2-spell-curves.html').write_text(page.read_text(encoding='utf8').replace('__SPELLS__',packed),encoding='utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--capture',type=Path)
    parser.add_argument('--vanilla-lua',type=Path,help='Regenerate the baseline using the 1.7.6 sources and LuaJIT')
    args=parser.parse_args()
    run(args.capture,args.vanilla_lua)
