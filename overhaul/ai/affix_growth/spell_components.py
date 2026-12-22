"""One record per meaningful damage component. Preserve units and conditions."""
from collections import defaultdict
import re

import numpy as np
from forecast import talent


def classify(d):
    records=defaultdict(list)
    def add(names,role='直击',note='',method='getDamage',mul=1,expr='',values=None):
        for short in names.split():
            i='T_'+short
            assert i in d.skills,i
            path,ln,_,text=d.evidence(i,method)
            v=d.values[i,method] if values is None else values
            assert v.shape==d.tl.shape and np.isfinite(v).all(),i
            match=re.search(r'combatTalent(SpellDamage|MindDamage|WeaponDamage)\(t,\s*([\d.]+),\s*([\d.]+)',text)
            label=expr
            if not label and match:
                b,h=map(float,match.groups()[1:])
                std=b+(h-b)*np.sqrt(d.tl/5) if match[1]=='WeaponDamage' else talent(d.tl,b,h)
                kind='W' if match[1]=='WeaponDamage' else 'S'
                if np.allclose(std,v,rtol=1e-8):
                    label=f'{kind}({b:g},{h:g})'
                elif np.allclose(std,v*2,rtol=1e-8):
                    label=f'{kind}({b:g},{h:g}) / 2'
                elif np.allclose(std,v*5,rtol=1e-8):
                    label=f'{kind}({b:g},{h:g}) / 5'
                elif np.allclose(std,v*6,rtol=1e-8):
                    label=f'{kind}({b:g},{h:g}) / 6'
                elif np.allclose(std,v*7,rtol=1e-8):
                    label=f'{kind}({b:g},{h:g}) / 7'
            label=label or method+'(L)'
            if mul!=1:
                label+=' × '+{2/3:'2/3',5/6:'5/6'}.get(mul,f'{mul:g}')
            records[i].append((role,v*mul,method,label,note))
    def inline(i,b,h,role,note,method='action',mul=1,plus=0):
        body=d.funcs['T_'+i][method][-1]
        assert re.search(r'combatTalentSpellDamage\(t,\s*'+str(b)+r',\s*'+str(h)+r'\b',body),i
        add(i,role,note,method,mul,f'S({b},{h})'+(f' + {plus}' if plus else ''),talent(d.tl,b,h)+plus)
    def tick(names,note,method='getDamage',mul=1):
        add(names,'每跳',note,method,mul)
    def proc(names,note,method='getDamage',mul=1):
        add(names,'条件伤害',note,method,mul)
    def weapon(names,note='单次武器倍率，另需武器基础、命中及副手规则',method='getDamage'):
        add(names,'武器倍率',note,method)

    # Celestial
    add('MOONLIGHT_RAY STARFALL SUN_BEAM SUN_FLARE MIND_BLAST')
    add('SEARING_LIGHT SHADOW_BLAST',note='首击，地面伤害另列')
    tick('SEARING_LIGHT','地面每回合，最多 4 跳',mul=.5)
    tick('SHADOW_BLAST','地面每回合，次数随持续时间变化',mul=.5)
    add('TWILIGHT_SURGE',note='光、暗各一段，表中为两段合计',mul=2,expr='(10 + 0.2R × Scale(1,5))')
    add('FLEE_THE_SUN SUNBURST',note='单目标命中一次')
    tick('CIRCLE_OF_SHIFTING_SHADOWS CIRCLE_OF_SANCTITY CIRCLE_OF_WARDING CELESTIAL_SURGE COLLAPSE TWILIGHT_GLYPH','范围内每次伤害参数')
    tick('PATH_OF_THE_SUN','路径伤害共 5 跳',mul=.2)
    tick('DARKEST_LIGHT','持续伤害参数','getDotDamage')
    tick('RIGHTEOUS_STRENGTH','触发灼烧后分 5 跳',mul=.2)
    proc('CHANT_ILLUMINATE HYMN_INCANTOR DIRGE_INTONER','受近战攻击反击，挽歌额外按角色 50 级','getDamageOnMeleeHit')
    proc('WEAPON_OF_LIGHT','武器命中时的光伤，不含武器本身')
    proc('WEAPON_OF_WRATH','随损失生命增加，这里仅列上限','getMaxDamage')
    proc('DEVOURER_STANCE','每次命中附加','getOnhit')
    proc('CORONA','每枚光弹','getLightDamage')
    proc('CORONA','每枚暗弹','getDarknessDamage')
    proc('GLYPHS_OF_FURY','刻印触发时的伤害','getTriggerDam')
    proc('BRANDISH','盾击命中后的光伤部分','getLightDamage')
    proc('RETRIBUTION','储存达到阈值时的伤害参数')
    proc('HYMN_NOCTURNALIST SEARING_SIGHT FIREBEAM','每次触发或每束，不乘目标数')
    proc('JUDGEMENT','移动时','getMoveDamage')
    proc('JUDGEMENT','爆炸时','getExplosionDamage')
    weapon('WAVE_OF_POWER ABSORPTION_STRIKE BRUTALIZE FINAL_SUNBEAM')
    for k in ['1','2']: weapon('FLASH_OF_THE_BLADE','第 '+k+' 段','get'+k+'Damage')
    for k in ['Inner','Outer']: weapon('DOOM_SPIRAL','内圈' if k=='Inner' else '外圈','get'+k+'Damage')
    weapon('SHIELD_OF_LIGHT BRANDISH CRUSADE','盾击','getShieldDamage')
    weapon('BRANDISH CRUSADE','武器段','getWeaponDamage')

    # Chronomancy
    add('DUST_TO_DUST',note='直射，物理与时空各半，不计以自身为中心的持续效果')
    add('REPULSION_BLAST',note='无碰撞加成')
    add('GRAVITY_SPIKE',note='只有一个目标且位于中心')
    add('RETHREAD STOP TIME_SKIP')
    add('TEMPORAL_BOLT',note='起点或基础命中，不计弹道距离增幅')
    add('ECHOES_FROM_THE_PAST',note='只计基础段，已损生命另算')
    tick('ATTENUATE','悖论 300 下 4 跳，悖论修正持续时间',mul=.25)
    tick('GRAVITY_WELL','每回合，目标持续留在区域内')
    proc('MATERIALIZE_BARRIER WARP_MINES SPATIAL_TETHER DIMENSIONAL_ANCHOR','每次触发，依赖场景或位移')
    proc('WEAPON_FOLDING WEAPON_MANIFOLD','命中附加或衍生攻击，未乘触发率')
    proc('COMMAND_BREATHE','每只时空猎犬的基础值')
    proc('SINGULARITY_ARROW','单目标中心引力爆炸，不含箭矢','getDamageAoE')
    proc('BLADE_SHEAR','额外时空伤害参数','getShear')
    weapon('WARP_BLADE BLINK_BLADE BLADE_SHEAR ARROW_STITCHING SINGULARITY_ARROW ARROW_ECHOES WARDEN_S_FOCUS BREACH THREAD_WALK THREAD_THE_NEEDLE')

    # Corruptions. Some damage coefficients occur only inside action callbacks.
    inline('CORRUPTED_NEGATION',28,120,'直击','')
    inline('BLOOD_SPRAY',10,190,'直击','疾病伤害另列')
    inline('BLOOD_SPRAY',10,220,'每跳','疾病成功时分 6 跳',mul=1/6)
    inline('CURSE_OF_DEATH',10,70,'每跳','持续 10 回合')
    inline('BURNING_HEX',4,90,'条件伤害','目标使用资源时')
    inline('VIRULENT_DISEASE',6,45,'每跳','持续 6 回合','do_disease',plus=7)
    inline('CYST_BURST',15,90,'条件伤害','再乘疾病种数')
    inline('EPIDEMIC',15,70,'每跳','持续 6 回合')
    inline('ACID_BLOOD',5,30,'每跳','触发后持续 5 回合','do_splash')
    inline('DRAIN',25,200,'直击','吸取活力')
    inline('DARKFIRE',28,220,'直击','火焰与暗影各半')
    inline('DEMON_PLANE',12,140,'每跳','场景伤害参数','activate')
    inline('SOUL_ROT',20,250,'直击','自带暴击率另算')
    inline('DARK_PORTAL',12,80,'每跳','每种疾病的伤害')
    proc('CORROSIVE_WORM','爆炸基础段，另有储伤')
    proc('POISON_STORM','每次施毒的输入值，实际伤害取决于叠毒与毒种')
    add('BLOOD_GRASP BONE_GRAB')
    add('BONE_SPEAR',note='无负面效果的基础伤害，条件倍率上限 2 倍')
    proc('BLOOD_BOIL','需目标已患病')
    proc('BONE_SPIKE RUIN INFESTATION','单次触发的基础值')
    add('CATALEPSY','效果倍率','乘剩余疾病总伤')
    tick('WORM_ROT','每回合酸与枯萎各一段，合计值，共 5 跳',mul=2)
    proc('WORM_ROT','结束爆发，另算虫群','getBurstDamage')
    tick('ELEMENTAL_DISCORD','火焰反击灼烧，分 5 跳','getFire',.2)
    proc('ACID_STRIKE','酸液溅射','getSplash')
    weapon('REND ACID_STRIKE DARK_SURPRISE SHADOW_VEIL SHADOWSTEP')
    add('SHADOW_GRASP',note='有可用拉取落点，冷却 20')
    proc('SHADOW_COMBAT','近战命中附加的暗影伤害')

    # Mage, alchemy, necromancy and spells used by hybrid classes
    add('LIGHTNING SHOCK NOVA',note='随机区间取均值',mul=2/3)
    add('CHAIN_LIGHTNING',note='两次嵌套随机取均值，只计一个目标',mul=5/6)
    add('MANATHRUST DIG MUDSLIDE BLACK_ICE CHILL_OF_THE_TOMB INVOKE_DARKNESS DISSOLVING_ACID FLASH_FREEZE FIREFLASH FREEZE FROZEN_GROUND ILLUMINATE ICE_SHARDS BLASTWAVE')
    add('THUNDERCLAP',note='物理与闪电两个半段相加',mul=2)
    add('FLAME',note='主击占一半，点燃另计',mul=.5)
    add('EARTHEN_MISSILES',note='全弹同一目标，每枚直击 40%，有效等级 5 时由 2 枚升至 3 枚，流血另算',
        expr='S(20,200) × 0.4 × 枚数',values=d.values['T_EARTHEN_MISSILES','getDamage']*.4*np.where(d.tl>=5,3,2))
    add('ELEMENTAL_ARRAY_BURST',note='光束基础段，未计进阶增幅')
    for short,h in [('THROW_BOMB',150),('SHOCKWAVE_BOMB',120)]:
        add(short,'直击','表内为一阶无威力特效。阶级相对一阶独立乘算，地形只影响炸弹投掷','action',
            expr=f'B(15,{h},一阶)',values=d.bombs['T_'+short,1])
    proc('CAUSTIC_GOLEM ICE_ARMOUR','傀儡触发的基础值')
    proc('AETHER_BEAM AETHER_BREACH','单次触发，不假设多次命中同一目标')
    proc('TORTURE_SOULS','需要灵魂吸取状态')
    proc('RIGOR_MORTIS','一层符合要求的效果，再乘 1 + 1.5 log₁₀(层数)')
    proc('GRIM_SHADOW STONE_WALL SHATTER SHATTERED_REMAINS ACROSS_THE_VEIL PHANTASMAL_SHIELD FRIGID_PLUNGE GELID_HOST SPIKES_OF_DECREPITUDE ARCANE_DESTRUCTION','单次触发，前置条件与次数另计')
    proc('ELDRITCH_INFUSION ELDRITCH_SPIKES IMPALING_SPIKES','联动的单次额外伤害')
    proc('FIERY_HANDS','近战附加伤害','getFireDamage')
    proc('SHOCK_HANDS','近战触发的闪电伤害','getIceDamage')
    proc('BODY_OF_FIRE','视野内火焰弹','getFireDamageInSight')
    proc('BODY_OF_FIRE','受击反伤','getFireDamageOnHit')
    proc('GRAVE_MISTAKE','无额外层数的基础值')
    proc('CORPSE_EXPLOSION','每具尸体的爆炸')
    proc('DISRUPTION_SHIELD','依赖已吸收伤害及法力，单次总量上限只列硬上限','getMaxDamageLimit')
    proc('RIVER_OF_SOULS LIVING_LIGHTNING CREPUSCULE','每枚投射物或每次触发')
    tick('CAUSTIC_MIRE DIRE_PLAGUE ARCANE_VORTEX FIRE_STORM HIEMAL_SHIELD DESOLATE_WASTE CORPSELIGHT PUTRESCENT_LIQUEFACTION CIRCLE_OF_DEATH ERUPTING_SHADOWS HURRICANE GLACIAL_VAPOUR TIDAL_WAVE INFERNO EARTHQUAKE BURNING_WAKE CLEANSING_FLAMES','持续或区域单次基础参数，不乘覆盖时间和目标数')
    tick('STONE_SPIKES POISONED_SPIKES','6 回合，需目标可受对应异常',mul=1/6)
    tick('CRUMBLING_EARTH','持续 4 回合',mul=.25)
    add('THUNDERSTORM','条件伤害','单个目标每次触发的随机均值',expr='(1 + S(15,80)) / 2',values=(1+d.values['T_THUNDERSTORM','getDamage'])/2)
    add('FLAMESHOCK','持续总量','分摊至燃烧震慑持续时间内，受免疫影响')
    add('IMPENDING_DOOM','效果倍率','乘目标当前生命，再受总量上限约束，分 10 回合',mul=.01)
    proc('IMPENDING_DOOM','总量上限，分 10 回合','getMax')
    weapon('EARTHEN_BARRIER BLUNT_THRUST')
    weapon('CHANNEL_STAFF','法杖伤害倍率','getDamageMod')
    add('STAFF_MASTERY STRENGTH_OF_PURPOSE','基础倍率','适用武器的训练倍率，先作用于武器基础，不进全局 INC',
        'getPercentInc',expr='1 + √(L/5)/1.5',values=1+np.sqrt(d.tl/5)/1.5)
    for short,b,h in [('ELDRITCH_BLOW',.6,1+talent(d.tl,50,300)/100),('ELDRITCH_FURY',.6,1.6),('ELDRITCH_SLAM',1.3,2.6)]:
        add(short,'武器倍率','每段倍率，盾牌及命中另计','action',expr='W(0.6,1+S(50,300)/100)' if short=='ELDRITCH_BLOW' else f'W({b},{h})',
            values=b+(h-b)*np.sqrt(d.tl/5))

    for names,k,note in [
        ('ACID_INFUSION LIGHTNING_INFUSION FIRE_INFUSION FROST_INFUSION','getIncrease','充能对应的伤害类型'),
        ('CHANT_RADIANT','getLightDamageIncrease','赞歌生效时，光与火'),
        ('HYMN_INCANTOR','getDarkDamageIncrease','圣诗生效时，暗影'),
        ('DEEPROCK_FORM','getDam','深岩形态下物理'),
        ('VOLCANIC_ROCK','getDam','深岩形态下奥术'),
        ('BOULDER_ROCK','getDam','深岩形态下自然'),
        ('ILLUMINATION','getLightDamageIncrease','光'),
        ('FIERY_HANDS WILDFIRE','getFireDamageIncrease','火'),
        ('SHOCK_HANDS','getIceDamageIncrease','闪电'),
        ('ETERNAL_NIGHT','getDamageIncrease','暗影与寒冷'),
        ('PURE_AETHER','getDamageIncrease','奥术'),
        ('UTTERCOLD','getColdDamageIncrease','寒冷'),
        ('CRYSTALLINE_FOCUS','getPhysicalDamageIncrease','物理'),
        ('TEMPEST','getLightningDamageIncrease','闪电')]:
        add(names,'INC 百分点',note+'，与同类增加相加',k)

    # Do not promote defence, healing, delay, accuracy or resource parameters to damage.
    d.special={'T_'+s:n for s,n in {
        'CORRUPTED_STRENGTH':'触发额外近战，取决于实际武器与有效施法',
        'GLYPHS':'伤害来自愤怒刻印的触发系数',
        'SHADOW_SIMULACRUM':'依赖复制对象与行动',
        'MIRROR_IMAGES':'镜像的输出取决于本体和镜像行动',
        'EXPLOSION_EXPERT':'只给炸弹投掷地形 MORE。5/5 时开阔地也有加成，详见上方实测',
        'OVERKILL':'过量伤害的比例，不能当作固定直击',
        'EMPATHIC_HEX':'反弹取决于目标造成的伤害',
        'HEALING_INVERSION':'依赖目标实际治疗量',
        'WEBS_OF_FATE':'依赖承受伤害',
        'BRAID_LIFELINES':'依赖分摊的伤害和目标数',
        'TEMPORAL_FUGUE':'复制体及其实际行动',
        'WARDEN_S_CALL':'武器和召唤体行动',
        'TEMPORAL_HOUNDS':'猎犬数量和行动另算',
        'CALL_OF_THE_MAUSOLEUM':'食尸鬼数量和行动另算',
        'CALL_OF_THE_CRYPT':'骷髅数量和行动另算',
        'ASSEMBLE':'召唤体实际属性和行动',
        'DREAD':'召唤体实际属性和行动',
        'ARCANE_COMBAT':'触发已学法术，需结合命中与触发率',
        'ORB_OF_THAUMATURGY':'取决于先前法术伤害',
        'MULTICASTER':'取决于重复的法术和触发概率'
    }.items() if 'T_'+s in d.skills}
    missing={i for i,k in d.values if k=='getDamage' and i not in records}
    assert not missing,missing
    return records
