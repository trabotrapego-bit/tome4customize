-- Isolated in-game regression scenarios. GPL-3.0-or-later.
local A=require "mod.class.combat.AilmentSystem"
local P=require "mod.class.combat.CombatPreview"
local D=require "engine.DamageType"
local M={}
local function near(a,b)
	assert(math.abs(a-b)<1e-6,("expected %.10f, got %.10f"):format(b,a))
end
function M.run(a,b,screenshot)
	local restored={}
	local function set(actor,field,v)
		local old=rawget(actor,field)
		restored[#restored+1]=function() actor[field]=old end
		actor[field]=v
	end
	local function reset()
		for _,id in ipairs({"STUNNED","FROZEN","OFFBALANCE","BURNING","SHOCKED","SPELLSHOCKED","BRAINLOCKED",
			"MARKED","SCOUNDREL","CONFUSED","SILENCED","CUT","POISONED","DAMAGE_SHIELD","SLOW","ELECTROCUTED"}) do
			if b:hasEffect("EFF_"..id) then b:removeEffect("EFF_"..id) end
		end
		b.oh_control,b.oh_protect,b.oh_hard=nil,nil,nil
		b.life=b.max_life
	end
	reset()
	local power=60
	local function powerValue() return power end
	local function saveValue() return 30 end
	local earth=a:getTalentFromId(a.T_EARTHQUAKE)
	local function project(kind,n,t,more)
		local state=more or {}
		state.crit_set,state.crit_power,state.oh_talent=true,1,t
		return D:get(kind).projector(a,b.x,b.y,kind,n or 20,state)
	end
	set(a,"combatSpellpower",powerValue)
	set(a,"combatMindpower",powerValue)
	set(a,"combatPhysicalpower",function() return 20 end)
	local bonus,rolls=false,0
	set(A,"rollBonus",function(rate)
		assert(rate>0 and rate<100)
		rolls=rolls+1
		return bonus
	end)
	set(b,"combatPhysicalResist",saveValue)
	set(b,"combatSpellResist",function() return 10 end)
	set(b,"combatMentalResist",function() return 40 end)
	set(b,"stun_immune",0)
	for _,name in ipairs({"ignite_chance","shock_chance","poison_chance","bleed_chance","cold_freezes","lightning_brainlocks","can_electrocute"}) do set(a,name,100) end
	for _,kind in ipairs({"FIRE","PHYSICAL","COLD","NATURE","LIGHTNING","MIND"}) do project(kind,400,earth) end
	assert(not next(b.oh_control or {}) and not b:hasEffect(b.EFF_BURNING) and not b.oh_hard and not b:hasEffect(b.EFF_SHOCKED))
	A.onHitCallback(a,b,function()
		b:setEffect(b.EFF_STUNNED,3,{src=a,apply_power=999})
	end)
	assert(not b.oh_hard and not next(b.oh_control or {}))
	-- A bow may carry an explicitly marked shot talent, independently of equipment procs.
	for _,r in ipairs(P.getSkillPreview(a,b).ailments) do
		assert(r.effect=="MARKED" or r.effect=="CUT" and a:knowTalent(a.T_FIRST_BLOOD))
	end
	reset()
	local other=A.preview{target=b,source=a,effect={name="OTHER",type="other"},school="magical",cross=true}
	assert(other.save==0 and other.group=="other" and not other.cross)
	set(a.talents,a.T_LACERATING_STRIKES,1)
	set(a.talents,a.T_SCOUNDREL,1)
	assert(A.basicType(a,nil,"FIRE")=="FIRE" and A.basicType(a,nil,"PHYSICAL")=="LACERATING_WOUND")
	project("PHYSICAL",100)
	assert(not b:hasEffect(b.EFF_CUT) and not next(b.oh_control or {}))
	project("LACERATING_WOUND",100)
	assert(b:hasEffect(b.EFF_SCOUNDREL) and b.oh_control.bleed)
	a.talents[a.T_LACERATING_STRIKES],a.talents[a.T_SCOUNDREL]=nil,nil
	reset()
	local before=P.getSkillPreview(a,b,earth)
	local ice=P.getSkillPreview(a,b,a:getTalentFromId(a.T_FREEZE))
	assert(ice.ailments[1].group=="physical" and ice.ailments[1].cross=="OFFBALANCE")
	local bolt=P.getSkillPreview(a,b,a:getTalentFromId(a.T_LIGHTNING))
	assert(bolt.ailments[1].group=="magical" and not bolt.ailments[1].cross)
	local burn=P.getSkillPreview(a,b,a:getTalentFromId(a.T_FLAME))
	assert(burn.ailments[1].group=="physical" and not burn.ailments[1].cross)
	local r=assert(before.ailments[1],"Earthquake has no marked projector")
	assert(r.group=="physical" and r.school=="magical" and r.turns==2 and r.cross=="OFFBALANCE")
	near(r.amount,200)
	assert(r.chance==100 and r.tierChance==100)
	if __module_extra_info.test_class then
		local mode,tg=game.target_mode,game.target.target_type
		game.target_mode,game.target.target_type=true,{talent=earth}
		local d=require("mod.dialogs.CharacterSheet").new(b)
		game:registerDialog(d)
		d.__showup=nil
		d:switchTo("general")
		screenshot("ailment-detail")
		game:unregisterDialog(d)
		power=30
		local equal=P.getSkillPreview(a,b,earth).ailments[1]
		assert(equal.chance==50 and equal.tierChance==50 and equal.turns==1 and equal.hits==2)
		d=require("mod.dialogs.CharacterSheet").new(b)
		game:registerDialog(d)
		d.__showup=nil
		d:switchTo("general")
		screenshot("ailment-even")
		game:unregisterDialog(d)
		power=60
		game.target_mode,game.target.target_type=mode,tg
	end
	assert(not b.oh_control)
	local H=require "mod.class.combat.HitCalculator"
	local roll=H.roll
	H.roll=function() return false,5 end
	project("PHYSICAL_STUN",4,earth)
	project("ICE",4,earth)
	H.roll=roll
	assert(not b.oh_control and not b.oh_hard and b.life==b.max_life,"missed projector applied an effect")
	project("PHYSICAL_STUN",4,earth)
	assert(b:hasEffect(b.EFF_STUNNED) and b:hasEffect(b.EFF_OFFBALANCE).dur==2)
	assert(not next(b.oh_control or {}))
	near(b.numbed,15)
	A.crossTier(b,a,"OFFBALANCE",1)
	near(b:hasEffect(b.EFF_OFFBALANCE).dur,2)
	near(b.numbed,15)
	reset()
	-- X=40. Two misses make the third hit certain without a cross-tier.
	power=26
	local stun={source=a,target=b,effect="STUNNED",school="magical",cross=true,duration=3}
	rolls=0
	local nextHit=A.preview(stun)
	assert(nextHit.low==40 and nextHit.high==140 and nextHit.chance==40 and nextHit.hits==3)
	assert(nextHit.tierChance==0 and nextHit.turns==0 and rolls==0)
	assert(not A.apply(stun) and not A.apply(stun))
	nextHit=A.preview(stun)
	assert(nextHit.current==80 and nextHit.chance==100 and nextHit.tierChance==0 and rolls==2)
	assert(A.apply(stun) and rolls==3 and not b:hasEffect(b.EFF_OFFBALANCE) and not next(b.oh_control))
	reset()
	-- Test both sides of each overflow boundary through real temporary effects.
	bonus=true
	for _,v in ipairs{{10,0,0},{11,102.5,0},{29,147.5,0},{30,150,1},{31,152.5,1},{49,197.5,1},{50,200,2}} do
		power=v[1]
		rolls=0
		nextHit=A.preview(stun)
		assert(nextHit.high==v[2] and nextHit.turns==v[3] and rolls==0)
		assert(A.apply(stun)==(v[2]>0))
		local tier=b:hasEffect(b.EFF_OFFBALANCE)
		assert((tier and tier.dur or 0)==v[3] and rolls==((power>10 and power<50) and 1 or 0))
		reset()
	end
	power=30
	b.stun_immune=.5
	nextHit=A.preview(stun)
	assert(nextHit.low==25 and nextHit.high==75 and nextHit.chance==0 and nextHit.hits==4 and nextHit.turns==0)
	bonus=false
	assert(not A.apply(stun) and A.preview(stun).chance==50)
	bonus=true
	assert(A.apply(stun) and not b:hasEffect(b.EFF_OFFBALANCE))
	b.stun_immune=0
	reset()
	-- Reducing the same 200-point hit can remove either one or both tiers.
	power=50
	for _,pair in ipairs{{.25,1},{.26,0}} do
		b.stun_immune=pair[1]
		assert(A.preview(stun).turns==pair[2] and A.apply(stun))
		local tier=b:hasEffect(b.EFF_OFFBALANCE)
		assert((tier and tier.dur or 0)==pair[2])
		reset()
	end
	b.stun_immune=0
	print("[OH TEST] ailment chance, guarantee, immunity and overflow boundaries")
	-- Different casters share a meter. Previous progress cannot grant a tier.
	power=30
	bonus=false
	assert(not A.apply{source=a,target=b,effect="STUNNED",school="magical",cross=true,duration=3})
	local caster={combatSpellpower=powerValue}
	near(A.preview{source=caster,target=b,effect="STUNNED",school="magical"}.current,50)
	assert(A.apply{source=caster,target=b,effect="STUNNED",school="magical",cross=true,duration=3,params={src=a}})
	assert(not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	power=90
	b.stun_immune=.5
	project("PHYSICAL_STUN",1,earth)
	assert(b:hasEffect(b.EFF_STUNNED) and not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	b.stun_immune=0
	assert(A.apply{source=a,target=b,effect="STUNNED",school="magical",duration=3,cross=true,params={no_ct_effect=true}})
	assert(not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	assert(A.apply{source=a,target=b,effect="STUNNED",school="magical",duration=3,cross=true,forced=true})
	assert(not b:hasEffect(b.EFF_OFFBALANCE) and not next(b.oh_control or {}))
	b:removeEffect(b.EFF_STUNNED)
	assert(b.oh_protect==2 and not A.apply{source=a,target=b,effect="FROZEN",duration=2,forced=true})
	A.tick(b) A.tick(b)
	-- Reproduce waking a vaulted NPC through real temporary-value removal.
	reset()
	local lightning=a:getTalentFromId(a.T_LIGHTNING)
	local unprotected=P.getSkillPreview(a,b,lightning)
	local guard=b:addTemporaryValue("invulnerable",1)
	local immune=b:addTemporaryValue("status_effect_immune",1)
	assert(not A.apply{source=a,target=b,effect="STUNNED",duration=3,forced=true})
	local shielded=P.getSkillPreview(a,b,lightning)
	assert(shielded.reason and shielded.max.total==0)
	project("LIGHTNING_ARC",133.1,lightning)
	near(b.life,b.max_life)
	b:removeTemporaryValue("invulnerable",guard)
	assert(b.invulnerable==0 and A.immunity(b,"shock")==1)
	b:removeTemporaryValue("status_effect_immune",immune)
	assert(b.status_effect_immune==0 and A.immunity(b,"shock")==0)
	local awake=P.getSkillPreview(a,b,lightning)
	assert(awake.reason==unprotected.reason)
	near(awake.max.total,unprotected.max.total)
	project("LIGHTNING_ARC",133.1,lightning)
	assert(b.life<b.max_life and b:hasEffect(b.EFF_SHOCKED) and b:hasEffect(b.EFF_ELECTROCUTED))
	b:removeEffect(b.EFF_ELECTROCUTED)
	assert(not b:attr("electrocuted"))
	print("[OH TEST] vault wake-up damage, preview and ailments")
	reset()
	set(b,"reduce_detrimental_status_effects_time",50)
	project("PHYSICAL_STUN",10,earth)
	assert(b:hasEffect(b.EFF_OFFBALANCE).dur==1 and b:hasEffect(b.EFF_STUNNED).dur==1)
	A.crossTier(b,a,"OFFBALANCE",3)
	near(b:hasEffect(b.EFF_OFFBALANCE).dur,2)
	near(b.numbed,15)
	b.reduce_detrimental_status_effects_time=nil
	reset()
	project("KINETIC_BEAM",5)
	assert(b:hasEffect(b.EFF_OFFBALANCE).dur==2 and not next(b.oh_control or {}))
	assert(not A.apply{source=a,target=b,effect="OFFBALANCE",duration=9,cross=true})
	assert(b:hasEffect(b.EFF_OFFBALANCE).dur==2)
	reset()
	power=30
	project("KINETIC_BEAM",5)
	assert(not b:hasEffect(b.EFF_OFFBALANCE) and not next(b.oh_control or {}))
	bonus=true
	project("KINETIC_BEAM",5)
	assert(b:hasEffect(b.EFF_OFFBALANCE).dur==1 and not next(b.oh_control or {}))
	bonus=false
	reset()
	power=60
	local event={}
	local duplicate={source=a,target=b,effect="STUNNED",school="physical",duration=3,event=event}
	rolls=0
	A.apply(duplicate)
	local partial=b.oh_control.stun.value
	A.apply(duplicate)
	near(b.oh_control.stun.value,partial)
	assert(partial==25 and rolls==1)
	reset()
	power=30
	set(a,"__project_source",{duration=3,damtype="PHYSICAL_STUN",grids={},oh_talent=a.T_EARTHQUAKE})
	project("PHYSICAL_STUN",1)
	near(b.oh_control.stun.value,50)
	project("PHYSICAL_STUN",100)
	assert(b:hasEffect(b.EFF_STUNNED) and not b:hasEffect(b.EFF_OFFBALANCE))
	a.__project_source=nil
	reset()
	power=30
	bonus=true
	b.stun_immune=.5
	b:setEffect(b.EFF_DAMAGE_SHIELD,4,{power=500})
	local life=b.life
	project("PHYSICAL_STUN",100,earth)
	near(b.life,life)
	near(b.oh_control.stun.value,75)
	assert(not b:hasEffect(b.EFF_STUNNED))
	project("PHYSICAL_STUN",10,earth)
	assert(b:hasEffect(b.EFF_STUNNED) and not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	bonus=false
	b.stun_immune=1
	project("PHYSICAL_STUN",10,earth)
	assert(not b.oh_control and not b.oh_hard)
	assert(not A.apply{source=a,target=b,effect="STUNNED",duration=3,forced=true})
	b.stun_immune=0
	power=90
	project("FIREBURN",200)
	assert(b:hasEffect(b.EFF_BURNING) and not b:hasEffect(b.EFF_OFFBALANCE))
	b:timedEffects()
	assert(not next(b.oh_control or {}))
	reset()
	power=30
	project("FIREBURN",10)
	near(b.oh_control.ignite.value,50)
	project("FIREBURN",200)
	assert(b:hasEffect(b.EFF_BURNING))
	local reference=b:hasEffect(b.EFF_BURNING).power
	reset()
	power=90
	project("FIREBURN",200)
	near(b:hasEffect(b.EFF_BURNING).power,reference)
	reset()
	project("PHYSICAL_STUN",20,earth,{oh_dot=true})
	project("PHYSICAL_STUN",20,earth,{no_reflect=true})
	assert(not b.oh_control and not b.oh_hard)
	power=40
	local c={source=a,target=b,effect="CONFUSED",duration=3,school="mental",params={power=20},cross=true}
	assert(not A.apply(c))
	near(b.oh_control.confusion.value,50)
	for i=1,3 do A.tick(b) end
	near(b.oh_control.confusion.value,50)
	A.tick(b)
	near(b.oh_control.confusion.value,40)
	power=60
	assert(A.apply(c) and b:hasEffect(b.EFF_BRAINLOCKED).dur==2)
	reset()
	power=30
	b:setEffect(b.EFF_SHOCKED,4,{src=a,oh_school="magical",apply_power=1})
	assert(b:hasEffect(b.EFF_SPELLSHOCKED).dur==2)
	assert(not next(b.oh_control or {}))
	reset()
	local heal=a:getTalentFromId(a.T_HEAL)
	local shield=a:getTalentFromId(a.T_SHIELDING)
	local arcane=a:getTalentFromId(a.T_ARCANE_SHIELD)
	set(a.talents,heal.id,3)
	set(a.talents,shield.id,3)
	set(a.talents,arcane.id,3)
	local function utility()
		return {a:combatTalentPhysicalUtility(earth,15,100),a:combatTalentMindUtility(earth,10,50),
			a:combatTalentSpellUtility(earth,20,440),a:combatTalentSpellUtility(earth,30,370),
			P.getSkillPreview(a,b,earth).max.total,heal.getHeal(a,heal),shield.getShield(a,shield),
			arcane.getShield(a,arcane),earth.getDamage(a,earth)}
	end
	local v=utility()
	power=100
	a.combatPhysicalpower=powerValue
	set(b,"combatPhysicalResist",function() return 80 end)
	set(b,"combatSpellResist",function() return 90 end)
	set(b,"combatMentalResist",function() return 70 end)
	for i,n in ipairs(utility()) do near(n,v[i]) end
	b.combatPhysicalResist=saveValue
	b.combatSpellResist=function() return 10 end
	b.combatMentalResist=function() return 40 end
	a.talents[heal.id]=4
	assert(heal.getHeal(a,heal)>v[6],"effective level must increase healing")
	-- A strong combined hit must not infer unmarked cold/physical effects.
	reset()
	power=90
	project("POISON",110)
	assert(b:hasEffect(b.EFF_POISONED) and not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	project("PHYSICALBLEED",120)
	assert(b:hasEffect(b.EFF_CUT) and not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	a.combatPhysicalpower=function() return 30 end
	local weapon=a:getObjectCombat(a:getInven("MAINHAND")[1],"mainhand") or a.combat
	set(a.turn_procs,"auto_melee_hit",true)
	a:attackTargetWith(b,weapon,D.WEAPON_STUN,.5)
	near(b.oh_control.stun.value,50)
	a:attackTargetWith(b,weapon,D.WEAPON_STUN,.5)
	assert(b:hasEffect(b.EFF_STUNNED) and not b:hasEffect(b.EFF_OFFBALANCE))
	reset()
	for i=#restored,1,-1 do restored[i]() end
	print("[OH TEST] v2 marked hits, shield, ground, DoTs, powers, saves and cross-tier")
end
return M
