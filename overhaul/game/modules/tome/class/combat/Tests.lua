-- ToME4 Overhaul. GPL-3.0-or-later.
-- Invoked only by the isolated Windows test profile after birth.
local D=require "mod.class.combat.DamageCalculator"
local S=require "mod.class.combat.CombatScaling"
local H=require "mod.class.combat.HitCalculator"
local A=require "mod.class.combat.AilmentSystem"
local P=require "mod.class.combat.CombatPreview"
local T={}
local function near(n,v)
	assert(math.abs(n-v)<.00001,("expected %g, got %g"):format(v,n))
end
local function summonMultipliers()
	local owner={damage_more={20,10,-25},more_by_type={FIRE={50},COLD={-10}},
		staff_attunement_more={FIRE=35},inc_damage={all=100},stunned=true,generic_damage_penalty=30}
	local pet={summoner=owner,damage_more={10},more_by_type={COLD={20}},staff_attunement_more={FIRE=15}}
	-- Follow the resulting type and combine the pet's own modifiers only once.
	local p=D.preview{source=pet,base={FIRE=100},convert={FIRE={COLD=50}},more={25}}
	local fire=1.2*1.1*1.5*1.35
	near(p.detail.FIRE.inherited_more,fire)
	near(p.detail.COLD.inherited_more,1.2*1.1)
	near(p.raw.FIRE,50*1.25*1.1*1.15*fire)
	near(p.raw.COLD,50*1.25*1.1*1.2*1.2*1.1)
	local child={summoner=pet}
	near(D.inheritedMore(child,"FIRE"),fire*1.1*1.15)
	near(D.preview{source=child,base={FIRE=100},dot=true}.total,100*fire*1.1*1.15)
	near(D.preview{source=child,base={FIRE=100},dot=true,snapshot=true}.total,100)
	owner.staff_attunement_more={}
	near(D.inheritedMore(pet,"FIRE"),1.2*1.1*1.5)
	owner.summoner=child
	near(D.inheritedMore(child,"FIRE"),1.2*1.1*1.5*1.1*1.15)
	child.summoner=child
	near(D.inheritedMore(child,"FIRE"),1)
end
function T.formulas()
	summonMultipliers()
	near(D.preview{base={PHYSICAL=100},increased={20,30},more={20,10}}.total,198)
	near(D.preview{base={PHYSICAL=100},convert={PHYSICAL={FIRE=50}},inc={PHYSICAL=100,FIRE=50}}.total,175)
	near(D.preview{base={PHYSICAL=100},armour=1000}.total,50)
	near(D.resist(50,20),30)
	near(D.resist(-10,20),-10)
	-- The vault counter may be absent, active, or explicitly zero after wake-up.
	for _,flag in ipairs({false,0,1,2,true}) do
		local blocked=flag~=false and flag~=0
		local target={invulnerable=flag}
		local ctx={source={ignore_invulnerability=0},target=target,base={LIGHTNING=133.1}}
		near(D.preview(ctx).total,blocked and 0 or 133.1)
		near(A.immunity(target,"shock"),blocked and 1 or 0)
		ctx.source.ignore_invulnerability=1
		near(D.preview(ctx).total,133.1)
		for _,field in ipairs({"status_effect_immune","negative_status_effect_immune","spell_negative_status_effect_immune"}) do
			near(A.immunity({[field]=flag},"shock"),blocked and 1 or 0)
		end
	end
	near(D.more{source={dazed=0,stunned=0}},1)
	near(D.more{source={dazed=1,stunned=0}},.5)
	near(D.more{source={dazed=0,stunned=1}},.5)
	near(A.dotValues({FIRE=100},{}).BURNING[1],20)
	local a={stun_immune=.5,max_life=400}
	local ok,v=A.addBuildup(a,"stun",100)
	assert(not ok) near(v,50)
	a.stun_immune=1
	ok,v=A.addBuildup(a,"stun",100) assert(not ok) near(v,0) near(a.oh_control.stun.value,50)
	near(D.preview{base={PHYSICAL=100},armour=1000,dot=true,snapshot=true,crit=2,more={100}}.total,100)
	local mixed=D.preview{base={PHYSICAL=100},skillConvert={PHYSICAL={FIRE=50}},convert={FIRE={COLD=100,LIGHTNING=100}}}
	assert(#mixed.steps==3)
	near(D.preview{base={PHYSICAL=100},skillGain={PHYSICAL={FIRE=25}},convert={FIRE={COLD=100}},less={20},reduced={20}}.total,80)
	near(D.preview{base={PHYSICAL=100},weapon={damage_gain={PHYSICAL={NATURE=20}},damage_more={25}}}.total,150)
	near(mixed.raw.COLD,25) near(mixed.raw.LIGHTNING,25) near(mixed.raw.PHYSICAL,50)
	near(H.distanceFactor(2),1) near(H.distanceFactor(9),.1)
	near(H.chance(100,100,true),81) near(H.chance(100,100,false),96)
	near(S.weaponBase({combatTrainingPercentInc=function() return .339935 end},{dam=14}),24.825779706000002)
	-- Deliberately start just before an entropy carry, then use a second attacker.
	local first={level=1,combatAttack=function() return 4 end}
	local second={level=1,combatAttack=first.combatAttack}
	local defender={level=1,player=true,combatDefense=function() return 4 end,oh_entropy=99,oh_entropy_turn=game.turn}
	local hit,chance=H.roll(first,defender,{distance=1})
	assert(hit and chance<100)
	near(defender.oh_entropy,chance-1)
	H.roll(second,defender,{distance=1})
	near(defender.oh_entropy,(2*chance-1)%100)
	defender.oh_entropy_turn=game.turn-40
	defender.oh_entropy=nil
	H.roll(first,defender,{distance=1})
	assert(defender.oh_entropy>=0 and defender.oh_entropy<100)
	near(A.dotValues({PHYSICAL=100,NATURE=25},{}).POISONED[1],25)
	near(A.dotValues({PHYSICAL=100},{player=true}).CUT[2],5)
	near(A.dotValues({PHYSICAL=100},{}).CUT[1],30)
	local defend={max_life=100,combatMentalResist=function() return 10 end}
	near(A.getThreshold(defend,"sleep"),100)
	near(A.getBuildup(10,10,0),100)
	near(A.getBuildup(10,30,0),0)
	near(A.getBuildup(10,70,0),0)
	near(A.getBuildup(50,30,0),200)
	near(A.getBuildup(60,30,0),200)
	near(A.getBuildup(90,30,.5),100)
	for diff=-21,21 do
		local rate=math.min(100,math.max(0,50+2.5*diff))
		local r=A.preview{source={combatMindpower=function() return 10+math.max(0,diff) end},
			target={combatMentalResist=function() return 10-math.min(0,diff) end},effect="SLEEP",school="mental"}
		near(r.rate,rate)
		near(r.chance,rate)
		near(r.amount,2*rate)
		near(r.low,rate==100 and 200 or rate)
		near(r.high,rate==0 and 0 or 100+rate)
		assert(r.hits==(rate>0 and math.ceil(100/rate) or nil))
	end
	near(A.getBuildup(60,0,.25),150)
	near(A.getBuildup(60,0,1),0)
	near(A.getBuildup(60,0,1.5),0)
	near(A.getBuildup(500,0,0),200)
	assert(S.ailmentPercent(50)=="50%" and S.ailmentPercent(152.5)=="152.5%")
	assert(S.ailmentPercent(99.999)=="<100%" and S.ailmentPercent(149.999)=="<150%" and S.ailmentPercent(199.999)=="<200%")
	for _,case in ipairs{{0,0},{99,0},{100,0},{101,0},{102.5,0},{149.99,0},{150,1},{152.5,1},{199.99,1},{200,2},{201,2},{250,3}} do
		assert(A.getCrossTierDuration(case[1])==case[2])
	end
	assert(not A.addBuildup(defend,"sleep",50))
	assert(A.addBuildup(defend,"sleep",50))
	near(D.preview{base={FIRE=100},source={resists_pen={FIRE=20}},target={resists={all=10,FIRE=40}}}.total,70)
	near(D.preview{base={FIRE=100},source={resists_pen={FIRE=20}},target={resists={all=10,FIRE=40}},dot=true}.total,50)
	near(D.preview{base={FIRE=100},target={resists={FIRE=140},resists_cap={all=75,FIRE=40}}}.total,10)
	local opponent={life=100}
	local preview={min={total=40},max={total=60},critMin={total=80},critMax={total=120},
		chance=55,crit=99.999,count=2,ctx={source={}}}
	local pools={time_shield=10,damage_shield=20}
	local loss=P.forecast(preview,opponent,pools)
	near(loss.life.low,50) near(loss.life.high,90)
	near(loss.shield.low,30) near(loss.shield.high,30)
	assert(not loss.life.kill and pools.damage_shield==20 and pools.time_shield==10)
	opponent.life=90
	assert(P.forecast(preview,opponent,pools).life.kill==S.label("May kill","可能击杀"))
	preview.crit=100
	loss=P.forecast(preview,opponent,pools)
	assert(loss.life.kill==S.label("Lethal","预计击杀"))
	near(loss.life.low,130) near(loss.life.high,210)
	loss=P.forecast(preview,opponent,{damage_shield=300})
	assert(loss.life.high==0 and loss.shield.low==160 and loss.shield.high==240)
	preview.reason="Blocked"
	assert(not P.forecast(preview,opponent,pools))
	local bar=require "mod.class.combat.CombatBar"
	local fill,least,most=bar.segments(100,.8,{low=10,high=30},100)
	assert(fill==80 and least==50 and most==70)
	print("[OH TEST] damage interval, multihit, guaranteed crit, absorption and lethality")
	print("[OH TEST] formulas")
end
local function screenshot(name)
	local img=game:takeScreenshot()
	if img then
		fs.mkdir("/screenshots")
		local file=fs.open("/screenshots/oh-"..name..".png","w")
		file:write(img)
		file:close()
	end
end
local function checkSheet(a)
	local d=require("mod.dialogs.CharacterSheet").new(a)
	game:registerDialog(d)
	d.__showup=nil -- capture the completed dialog, not its opening transition
	for _,kind in ipairs({"general","attack","defence","talents","equipment","general"}) do
		print("[OH TEST] tab",kind)
		d.oh_open=true
		d["c_"..kind].selected=true
		d:switchTo(kind)
		if __module_extra_info.test_class and a==game.player then
			screenshot(kind)
		end
	end
	game:unregisterDialog(d)
end
-- Exercise the same mouse zones as the general tab of the cursor sheet.
local function checkStatusHover(b)
	b.rank=2
	b:learnTalent(b.T_ARCANE_POWER,true,1)
	b:forceUseTalent(b.T_ARCANE_POWER,{ignore_energy=true,ignore_cd=true,ignore_resources=true,no_talent_fail=true})
	assert(b:isTalentActive(b.T_ARCANE_POWER))
	b:setEffect(b.EFF_REGENERATION,4,{power=12.5})
	b:setEffect(b.EFF_STUNNED,2,{src=a,oh_forced=true})
	local d=require("mod.dialogs.CharacterSheet").new(b)
	game:registerDialog(d)
	d.__showup=nil
	d:switchTo("general")
	local mouse=d.c_desc.mouse
	local function hover(id)
		local zone=assert(mouse.areas_name[id],"missing hover zone "..id)
		mouse:receiveMouseMotion("none",zone.x1+2,zone.y1+2,0,0)
		return assert(game.tooltip.old_text):toString()
	end
	local talent=b:getTalentFromId(b.T_ARCANE_POWER)
	assert(hover(talent.id):find(talent.info(b,talent),1,true),"missing sustained talent details")
	for _,id in ipairs({b.EFF_REGENERATION,b.EFF_STUNNED}) do
		local e,p=b.tempeffect_def[id],b:hasEffect(id)
		local text=hover(id)
		assert(text:find(e.desc,1,true) and text:find(e.long_desc(b,p),1,true),"missing effect details "..id)
	end
	assert(b:hasEffect(b.EFF_STUNNED).dur==2)
	screenshot("status-hover")
	require("mod.class.tooltip.Tests").status(screenshot)
	game:tooltipHide()
	game:unregisterDialog(d)
	print("[OH TEST] status hover")
end
function T.birth(b,sub)
	local class=assert(({Berserker="Warrior",Archer="Warrior",Archmage="Mage",Alchemist="Mage",Solipsist="Psionic",Summoner="Wilder"})[sub])
	b:setDescriptor("sex","Female")
	b:setDescriptor("world","Maj'Eyal")
	b:setDescriptor("difficulty","Normal")
	b:setDescriptor("permadeath","Adventure")
	b:setDescriptor("race","Human")
	b:setDescriptor("subrace","Cornac")
	b:setDescriptor("class",class)
	b:setDescriptor("subclass",sub)
	b:atEnd("created")
end
function T.run()
	if __module_extra_info and __module_extra_info.affix_survey then return require("mod.class.combat.AffixSurvey").run() end
	print("[OH TEST] begin")
	T.formulas()
	local a=game.player
	if a.descriptor.subclass=="Berserker" then require("mod.class.combat.Balance").run(a) end
	print("[OH TEST] UI",game.w,game.h,config.settings.tome.uiset_mode,config.settings.locale)
	if __module_extra_info.test_class then assert(a.descriptor.subclass==__module_extra_info.test_class) end
	local stats=P.getSkillPreview(a)
	assert(stats.min and stats.max.total>=stats.min.total)
	print("[OH TEST] character",a.descriptor.subclass,a.max_life,stats.min.total,stats.max.total)
	local start=a.energy.value
	local map=game.level.map
	assert(a:tooltip(a.x,a.y,a))
	checkSheet(a)
	-- The keyboard birth path can complete before the first map repaint.
	a:doFOV()
	local x,y
	for ix=a.x-1,a.x+1 do
		for iy=a.y-1,a.y+1 do
			if map:isBound(ix,iy) and map.seens(ix,iy) and not map(ix,iy,map.ACTOR) and not map:checkEntity(ix,iy,map.TERRAIN,"block_move",a) then x,y=ix,iy end
		end
	end
	assert(x and y,"no visible free neighbour for combat test")
	local b=require("mod.class.NPC").new{name="OverhaulDummy",display="d",image="npc/humanoid_human_bandit.png",color=colors.WHITE,
		type="humanoid",subtype="human",faction="enemies",max_life=10000,life=10000,
		rank=2,level=1,combat_armor=5,combat_def=3,combat={dam=5,damrange=1.2},
		resists={FIRE=50},ai="dumb_talented_simple",never_move=1}
	b:resolve() b:resolve(nil,true)
	game.zone:addEntity(game.level,b,"actor",x,y)
	b.life=b.max_life
	assert(b:tooltip(x,y,a))
	local t=a:getTalentFromId(a.T_STUNNING_BLOW_ASSAULT)
	if __module_extra_info.test_class then
		-- Exercise the engine RNG too. See AilmentTests for both forced outcomes.
		for _,rate in ipairs{2.5,50,97.5} do
			rng.seed(5347)
			local successes=0
			for i=1,100000 do
				if A.rollBonus(rate) then successes=successes+1 end
			end
			print("[OH TEST] application rate",rate,successes,100000)
			assert(math.abs(successes/1000-rate)<(rate==50 and 1 or .35))
		end
		rng.seed(5347)
		local control=rng.float(0,1)
		rng.seed(5347)
		for i=1,10 do
			P.getSkillPreview(a,b,t)
			require("mod.class.combat.CombatStats").getSnapshot(b)
			assert(b:tooltip(x,y,a))
		end
		near(rng.float(0,1),control)
		print("[OH TEST] preview RNG")
	end
	local p=P.getSkillPreview(a,b,t)
	assert(p.count==2 and p.max.total>=p.min.total)
	checkSheet(b)
	local old=game.mouse.last_pos
	local mx,my=map:getTileToScreen(x,y,true)
	game.mouse.last_pos={x=mx,y=my}
	assert(game.key:receiveKey(99,false,true,false,false,nil,false,"c",false),"Shift+C binding")
	local dialog=game.dialogs[#game.dialogs]
	assert(dialog and dialog.actor==b,"cursor must inspect visible dummy")
	game:unregisterDialog(dialog)
	game.mouse.last_pos=old
	print("[OH TEST] cursor sheet")
	local function checkMeters(count,filename)
		local tip=assert(b:tooltip(x,y,a))
		local total=0
		for _,v in pairs(tip.oh_meters) do
			if v.kind~="life" and v.kind~="shield" then
				assert(v.ratio>0)
				total=total+1
			end
		end
		assert(total==count)
		if filename and __module_extra_info.test_class then
			game.tooltip:displayAtMap(x,y,game.w*.52,game.h*.21,tip,true,1)
			game.tooltip_x,game.tooltip_y={},{}
			screenshot(filename)
			game.tooltip_x,game.tooltip_y=nil,nil
		end
	end
	checkMeters(0)
	local invisible={x=b.x,y=b.y,stealth=99}
	assert(not require("mod.class.combat.CombatStats").visible(invisible,a))
	A.addBuildup(b,"stun",.72*A.getThreshold(b,"stun"))
	A.addBuildup(b,"freeze",.31*A.getThreshold(b,"freeze"))
	checkMeters(2,"hover")
	if __module_extra_info.test_class then
		local active,oldTarget=game.target_mode,game.target.target_type
		local selected=a.descriptor.subclass=="Archmage" and a:getTalentFromId(a.T_FLAME) or t
		game.target_mode=true
		game.target.target_type={talent=selected}
		assert(P.current()==selected and not P.aimed() and not b:tooltip(x,y,a).oh_attack)
		game.target_mode="exclusive"
		assert(P.aimed()==selected)
		local info=b:tooltip(x,y,a)
		assert(info:toString():find(selected.name,1,true))
		checkMeters(2,"hover-skill")
		game.target_mode,game.target.target_type=active,oldTarget
	end
	A.addBuildup(b,"silence",.001*A.getThreshold(b,"silence"))
	A.addBuildup(b,"disarm",.11*A.getThreshold(b,"disarm"))
	checkMeters(4)
	if __module_extra_info.test_class then require("mod.class.tooltip.Tests").meters(a,b,x,y,screenshot) end
	local rev=b.oh_ui_rev
	assert(A.addBuildup(b,"stun",A.getThreshold(b,"stun")))
	assert(b.oh_ui_rev>rev)
	checkMeters(3)
	for i=1,7 do A.tick(b) end
	checkMeters(0,"hover-empty")
	print("[OH TEST] active meters, cap and reset")
	assert(not b.oh_entropy and a.energy.value==start)
	local dt=require "engine.DamageType"
	local life=b.life
	-- Test a burn snapshot on a guaranteed application, regardless of class.
	local oldPower=rawget(a,"combatSpellpower")
	a.combatSpellpower=function() return b:combatPhysicalResist()+20 end
	dt:get("FIREBURN").projector(a,x,y,"FIREBURN",200,{crit_set=true,crit_power=1})
	a.combatSpellpower=oldPower
	assert(b.life<life and b:hasEffect(b.EFF_BURNING))
	print("[OH TEST] hit burn",life-b.life,b:hasEffect(b.EFF_BURNING).power)
	local cur=b.life
	b:timedEffects()
	assert(b.life<cur and not b.oh_entropy)
	b:removeEffect(b.EFF_BURNING)
	local function testShield()
		local oldS,oldA,oldM=b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max
		b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max=1,45,200
		local stats=require("mod.class.combat.CombatStats").getSnapshot(b)
		near(stats.shield,45) near(stats.capacity,200)
		local found=false
		for _,m in pairs(b:tooltip(x,y,a).oh_meters) do if m.kind=="shield" then near(m.ratio,.225) found=true end end
		assert(found)
		b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max=oldS,oldA,oldM
	end
	testShield()
	local w=a.combat
	if a.descriptor.subclass=="Berserker" then w=a:getInven("MAINHAND")[1].combat end
	a.turn_procs.auto_melee_hit=true
	life=b.life
	a:attackTargetWith(b,w,nil,1)
	a.turn_procs.auto_melee_hit=nil
	assert(b.life<life)
	print("[OH TEST] melee",life-b.life)
	local cls=a.descriptor.subclass
	local actual
	life=b.life
	if cls=="Archer" then
		local shot=P.getSkillPreview(a,b)
		assert(shot.ctx.ranged)
		a.archery_projectile(x,y,{archery={weapon=shot.ctx.weapon,ammo=shot.ctx.ammo},talent_id=a.T_SHOOT},a,{})
		actual=life-b.life
		assert(actual>0)
	elseif cls=="Solipsist" or cls=="Archmage" then
		local talent=a:getTalentFromId(cls=="Solipsist" and a.T_MIND_SEAR or a.T_FLAME)
		local skill=P.getSkillPreview(a,b,talent)
		local raw=talent.getDamage(a,talent)
		local kind=cls=="Solipsist" and "MIND" or "FIREBURN"
		dt:get(kind).projector(a,x,y,kind,raw,{crit_set=true,crit_power=1,oh_talent=talent})
		actual=life-b.life
		near(actual,skill.max.total)
	elseif cls=="Summoner" then
		local summon=require("mod.class.NPC").new{name="Test summon",type="animal",subtype="hound",summoner=a,faction=a.faction,combat={dam=10,damrange=1.1}}
		summon:resolve() summon:resolve(nil,true)
		local xx,yy=util.findFreeGrid(x,y,2,true,{[map.ACTOR]=true})
		game.zone:addEntity(game.level,summon,"actor",xx,yy)
		near(S.crit(summon),1.7)
		local original=a.damage_more
		a.damage_more={20}
		local id=a:addTemporaryValue("staff_attunement_more",{NATURE=35,PHYSICAL=35})
		local basic=P.getSkillPreview(summon,b)
		near(basic.max.detail.PHYSICAL.inherited_more,1.2*1.35)
		near(summon:damDesc("NATURE",50),50*1.2*1.35)
		dt:get("NATURE").projector(summon,x,y,"NATURE",50,{crit_set=true,crit_power=1,always_hit=true})
		actual=life-b.life
		near(actual,50*1.2*1.35)
		local d=require("mod.dialogs.CharacterSheet").new(summon)
		game:registerDialog(d)
		d.__showup=nil
		d.oh_open=true
		d:switchTo("attack")
		screenshot("summoner-bonus")
		game:unregisterDialog(d)
		local copy=a:cloneActor{summoner=a}
		assert(copy.summoner==a)
		near(copy:damDesc("NATURE",50),50*1.2*1.35)
		a:removeTemporaryValue("staff_attunement_more",id)
		a.damage_more=original
		near(summon:damDesc("NATURE",50),50)
		print("[OH TEST] summoner bonuses, preview, live equipment and self-clone",actual)
		game.level:removeEntity(summon,true)
	else
		local before=P.getSkillPreview(a,b)
		local id=a:addTemporaryValue("inc_damage",{PHYSICAL=30})
		local after=P.getSkillPreview(a,b)
		assert(after.max.total>before.max.total)
		a:removeTemporaryValue("inc_damage",id)
		near(P.getSkillPreview(a,b).max.total,before.max.total)
		local stat=a:addTemporaryValue("inc_stats",{[a.STAT_STR]=100,[a.STAT_MAG]=100})
		near(P.getSkillPreview(a,b).max.total,before.max.total)
		a:removeTemporaryValue("inc_stats",stat)
	end
	print("[OH TEST] class hit",cls,actual or "stat-invariance")
	b.rank=4
	b:setEffect(b.EFF_STUNNED,5,{src=a,oh_forced=true})
	assert(b:hasEffect(b.EFF_STUNNED) and b:hasEffect(b.EFF_STUNNED).dur==1)
	b:removeEffect(b.EFF_STUNNED)
	assert(b.oh_protect==2)
	assert(not A.addBuildup(b,"freeze",1e6))
	A.tick(b) A.tick(b)
	assert(A.addBuildup(b,"freeze",1e6))
	b:setEffect(b.EFF_CUT,2,{src=a,power=20,oh_snapshot=true,oh_forced=true})
	b:setEffect(b.EFF_CUT,3,{src=a,power=10,oh_snapshot=true,oh_forced=true})
	near(b:hasEffect(b.EFF_CUT).power,20)
	b:timedEffects() b:timedEffects()
	near(b:hasEffect(b.EFF_CUT).power,10)
	print("[OH TEST] control and stacks")
	require("mod.class.combat.AilmentTests").run(a,b,screenshot)
	if __module_extra_info.test_class then
		checkStatusHover(b)
		require("mod.class.tooltip.Tests").run(a,b,x,y,screenshot)
		if cls=="Archmage" then
			require("mod.class.combat.StaffTests").run(a,b)
			require("mod.class.ParticleCacheTests").run()
		end
	end
	game.level:removeEntity(b,true)
	if not __module_extra_info.test_class then
		A.addBuildup(a,"silence",87.5)
		A.crossTier(a,nil,"OFFBALANCE",9)
	end
	print("[OH TEST] PASS")
end
return T
