"""Commensurable hit examples. These are counterfactual skill budgets, not recorded DPS."""
import numpy as np
from forecast import write, talent

# Choose a named non-weapon spell packet even for hybrids. Use the actual initial
# mastery of its tree, which can differ between owners of the same talent.
CASES={
    'Archmage': ('LIGHTNING','闪电随机上下限的均值'),
    'Necromancer': ('BLACK_ICE','单目标，不计随从后续增益'),
    'Paradox Mage': ('DUST_TO_DUST','直射，两种伤害各半'),
    'Corruptor': ('SOUL_ROT','额外暴击率只计入装备示例'),
    'Anorithil': ('MOONLIGHT_RAY','单体暗影射线'),
    'Alchemist': ('THROW_BOMB','爆破专家 5/5，按开阔地实测格数，未计傀儡'),
    'Arcane Blade': ('LIGHTNING','主动施放，不计近战触发'),
    'Shadowblade': ('SHADOW_GRASP','近身有落点，冷却 20，非持续输出'),
    'Reaver': ('SOUL_ROT','本职业该系初始精通为 1.0'),
    'Stone Warden': ('DIG','地系直击，未计盾与尖刺联动'),
    'Sun Paladin': ('SUN_BEAM','未触发太阳复仇'),
    'Temporal Warden': ('STOP','锁定系，初始精通 1.0，不含弓剑')
}
ROTATIONS={
    'Archmage':'LIGHTNING MANATHRUST CHAIN_LIGHTNING LIGHTNING MANATHRUST SHOCK',
    'Necromancer':'INVOKE_DARKNESS BLACK_ICE TORTURE_SOULS INVOKE_DARKNESS CHILL_OF_THE_TOMB BLACK_ICE',
    'Paradox Mage':'DUST_TO_DUST REPULSION_BLAST GRAVITY_SPIKE DUST_TO_DUST STOP REPULSION_BLAST',
    'Corruptor':'SOUL_ROT BLOOD_GRASP DRAIN DARKFIRE SOUL_ROT BLOOD_SPRAY',
    'Anorithil':'SHADOW_BLAST SEARING_LIGHT MOONLIGHT_RAY TWILIGHT_SURGE STARFALL MOONLIGHT_RAY',
    'Alchemist':'THROW_BOMB DISSOLVING_ACID THUNDERCLAP SHOCKWAVE_BOMB THROW_BOMB FLASH_FREEZE'
}


def compare(d,components):
    def curve(i):
        return next(v for tag,v,*_ in components[i] if tag in ('直击','条件伤害'))

    def rank(i,c,r):
        return round(d.cls[c][d.skills[i][0]]*r,3)

    def bomb(i):
        return i in {'T_THROW_BOMB','T_SHOCKWAVE_BOMB'}

    # Support talents stay at 5/5 as the active rank varies. Use the same
    # measured open-ground projection in all three versions.
    def area(i):
        return d.terrain['open',i,'MOONSTONE'][1] if bomb(i) else 1.

    def value(i,c,r,tier=1,power=False):
        if bomb(i):
            return d.at(d.bombs[i,tier],rank(i,c,r))*(1+tier*.05 if power else 1.)*area(i)
        return d.at(curve(i),rank(i,c,r))

    def original(i,c,r,tier=1,power=False,common=False):
        idx=2 if common else int(power)
        return d.original[i,rank(i,c,r),tier if bomb(i) else 1][idx]*area(i)

    def trial(i,c,r,tier=1,power=False):
        if not bomb(i):
            return value(i,c,r)
        raw=talent(rank(i,c,r),15,150 if i=='T_THROW_BOMB' else 120)
        return raw*(1+.1*(tier-1))*(1+tier*.05 if power else 1.)*area(i)

    def crit(i,c,r):
        return d.at(d.values[i,'getCritChance'],rank(i,c,r)) if i=='T_SOUL_ROT' else 0.

    def equipped(i,c,r,hit):
        chance=0 if i=='T_FLASH_FREEZE' else min(100,41+crit(i,c,r))
        return hit*1.46*(1+chance*.0151)

    def mean(f,ids,c,r,tier=1,power=False):
        return sum(f(i,c,r,tier,power) for i in ids)/len(ids)

    def order(c):
        return ['T_'+s for s in ROTATIONS[c].split()]

    # Take a separate reference for each version, at the SAME investment.
    # The earlier linear experiment is kept for comparison only.
    def relative(ids,c,refids,r,tier,power):
        result=[]
        for f in (original,trial,value):
            hero=mean(f,ids,c,r,tier,power)
            mage=mean(f,refids,'Archmage',r)
            result.extend((hero,mage,hero/mage))
        return result

    def ratios(ids,c,refids,series):
        out=[]
        for tier,power in ([(k,b) for k in range(1,6) for b in (False,True)] if any(map(bomb,ids)) else [(1,False)]):
            nums=relative(ids,c,refids,5,tier,power)
            common=sum(original(i,c,5,tier,power,True) for i in ids)/len(ids) if not power else nums[0]
            out.append([50,5,series,c,d.job(c),tier if any(map(bomb,ids)) else '',int(power),*nums,
                        nums[8]/nums[2],common/nums[1]])
        return out

    assert set(CASES)==set(d.cls)
    full,rows,examples=[],[],[]
    for c,(short,note) in CASES.items():
        i='T_'+short
        v=[value(i,c,r) for r in range(1,7)]
        top=value(i,c,5,5)
        full+=ratios([i],c,['T_LIGHTNING'],'single')
        rows.append([c,d.job(c),i,d.name(i),rank(i,c,1),d.skills[i][8],*v[:5],top,
                     top/value('T_LIGHTNING','Archmage',5)*100,equipped(i,c,5,top),
                     (value(i,c,6,5)/top-1)*100,note])
        examples.append(dict(job=d.job(c),name=d.name(i),id=i,cd=d.skills[i][8],mastery=rank(i,c,1),
                             note=note,v=v[:5],plus=v[5],crit=[crit(i,c,r) for r in range(1,6)]))
    write('spell-class-hits.csv','class class_zh id spell mastery cooldown p1 p2 p3 p4 p5 p5_t5 vs_lightning_pct equal_gear plus_one_pct note'.split(),rows)
    window,slots,scenarios=[],[],[]
    for c in ROTATIONS:
        ids=order(c)
        full+=ratios(ids,c,order('Archmage'),'six')
        for j,i in enumerate(ids):
            if i in ids[:j]:
                prev=max(n for n in range(j) if ids[n]==i)
                assert j-prev>=int(d.skills[i][8]),i
            slots.append([d.job(c),j+1,i,d.name(i),d.skills[i][8],value(i,c,5),value(i,c,5,5),crit(i,c,5)])
        for r in range(1,6):
            v=[value(i,c,r) for i in ids]
            before=sum(v)/6
            tier=np.array([value(i,c,r,5) for i in ids])
            gear=sum(equipped(i,c,r,x) for i,x in zip(ids,tier))/6
            # Fixed window sensitivity only. Keep explicit effects separate.
            extra=0.
            if c=='Anorithil':
                ticks=min(5,d.at(d.values['T_SHADOW_BLAST','getDuration'],rank(ids[0],c,r)))
                extra=v[0]*.5*ticks+v[1]*.5*4
            ref=mean(value,order('Archmage'),'Archmage',r)
            window.append([c,d.job(c),r,before,tier.mean(),100*tier.mean()/ref,gear,
                           (tier.sum()+extra)/6,extra])
        # Ratios in the comparison columns always refer to unmodified, noncritical hits.
        def by_rank(r):
            variants=[]
            for k in (range(1,6) if c=='Alchemist' else [1]):
                for b in ([False,True] if c=='Alchemist' else [False]):
                    nums=relative(ids,c,order('Archmage'),r,k,b)
                    variants.append(nums[2::3])
            return variants
        scenarios.append(dict(job=d.job(c),ids=ids,sequence=[d.name(i) for i in ids],
            terms=[[value(i,c,r) for i in ids] for r in range(1,6)],
            bonus=[[crit(i,c,r) for i in ids] for r in range(1,6)],
            relative=[by_rank(r) for r in range(1,6)],after=[row[-1] for row in window[-5:]]))
    write('spell-six-casts.csv','class class_zh points t1 t5 vs_mage_t5_pct t5_equal_gear t5_with_ground ground_total'.split(),window)
    write('spell-cast-order.csv','class_zh cast id spell cooldown p5_t1 p5_t5 extra_crit'.split(),slots)
    write('poe2-v2-level50-spell-ratios.csv',('level points series class class_zh tier power_effect '
          'vanilla vanilla_mage vanilla_ratio linear_trial trial_mage trial_ratio '
          'current current_mage current_ratio ratio_retained vanilla_ratio_fixed_power79_4').split(),full)
    terrain=[]
    for shape,label in [('open','开阔地'),('wall','贴墙'),('corner','墙角'),('corridor','一格宽通道')]:
        for gem in ['MOONSTONE','DIAMOND']:
            power=gem=='DIAMOND'
            n,ratio,throw=d.terrain[shape,'T_THROW_BOMB',gem]
            m,shock_ratio,shock=d.terrain[shape,'T_SHOCKWAVE_BOMB',gem]
            assert shock_ratio==1
            def one(i,old):
                if old:
                    hit=d.original[i,6.5,5 if bomb(i) else 1][int(power)]
                    return hit*(ratio if i=='T_THROW_BOMB' else 1)
                return {'T_THROW_BOMB':throw,'T_SHOCKWAVE_BOMB':shock}.get(i,value(i,'Alchemist',5))
            old,now=[sum(one(i,o) for i in order('Alchemist'))/6 for o in (True,False)]
            old_mage=mean(original,order('Archmage'),'Archmage',5)
            new_mage=mean(value,order('Archmage'),'Archmage',5)
            np.testing.assert_allclose(old,now,rtol=1e-10)
            if shape=='open':
                np.testing.assert_allclose(now,mean(value,order('Alchemist'),'Alchemist',5,5,power),rtol=1e-10)
            terrain.append(dict(shape=shape,terrain=label,gem=gem,throw_grids=n,shock_grids=m,
                expert_more_pct=100*(ratio-1),throw_176=one('T_THROW_BOMB',True),throw_hit=throw,
                shock_176=one('T_SHOCKWAVE_BOMB',True),shock_hit=shock,mean_176=old,mean_current=now,
                ratio_176=old/old_mage,ratio_current=now/new_mage))
    write('poe2-v2-level50-bomb-terrain.csv',list(terrain[0]),[list(row.values()) for row in terrain])
    print('Six casts, average direct hit and identical gear',[(row[1],round(float(row[4]),2),round(float(row[6]),2)) for row in window if row[2]==5])
    gem_mult=[[value('T_THROW_BOMB','Alchemist',r,k)/value('T_THROW_BOMB','Alchemist',r)
               for k in range(1,6)] for r in range(1,7)]
    return dict(examples=examples,scenarios=scenarios,gemMult=gem_mult,terrain=terrain,openMult=area('T_THROW_BOMB'))
