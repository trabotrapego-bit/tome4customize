-- ToME4 Overhaul. GPL-3.0-or-later. Disposable Archmage combat matrix only.
local D=require "mod.class.combat.DamageCalculator"
local P=require "mod.class.combat.CombatPreview"
local S=require "mod.class.combat.CombatScaling"
local Staff=require "mod.class.combat.StaffAttunement"
local DT=require "engine.DamageType"
local T={}
local function near(x,y)
	assert(x and math.abs(x-y)<1e-6,("staff expected %.9f, got %s"):format(y,tostring(x)))
end

local function equipment()
	local list=require("mod.class.Object"):loadList("/data/general/objects/objects-maj-eyal.lua",true)
	local bases,arts={},{}
	for _,o in ipairs(list) do
		if o.subtype=="staff" then
			if o.unique then arts[o.name]=o
			elseif o.rarity and o.material_level and o.level_range then bases[o.material_level]=o end
		end
	end
	local peak=require("mod.class.Object"):loadList("/data/zones/high-peak/objects.lua",true)
	arts["Awakened Staff of Absorption"]=peak.STAFF_ABSORPTION_AWAKENED
	local function make(o)
		return game.zone:finishEntity(game.level,"object",assert(o),-1000)
	end
	for name,n in pairs({["Staff of Destruction"]=4, Eclipse=4, ["Kor's Fall"]=4,
		["Telos's Staff (Top Half)"]=4, ["Lost Staff of Archmage Tarelion"]=4,
		["Telos Spire of Power"]=6, ["Awakened Staff of Absorption"]=4, Penitence=0,
		["Crystal Shard"]=0, ["Gravitational Staff"]=0}) do
		local o=make(assert(arts[name],name))
		local w=o.wielder
		local count=0
		for kind,v in pairs(w.staff_attunement_more or {}) do
			count=count+1
			assert(not (w.inc_damage and w.inc_damage[kind]),name)
			near(v,S.staffMore(o.combat.staff_power or o.combat.dam))
		end
		assert(count==n,name.." attunement count "..count)
		if name=="Crystal Shard" then near(w.inc_damage.ARCANE,18) end
		if name=="Awakened Staff of Absorption" then near(w.resists_pen.FIRE,30) end
		if name=="Telos Spire of Power" then near(w.damage_affinity.ARCANE,15) end
		if name=="Penitence" then near(w.resists.NATURE,30) end
		if name=="Gravitational Staff" then
			assert(#Staff.types(o)==1 and Staff.types(o)[1]=="PHYSICAL")
			assert(not o:descAttribute("COMBAT_ELEMENT"):find(Staff.name("starstaff"),1,true))
		end
	end
	return function(i) return make(bases[i]) end
end

-- Exercise the actual chat callbacks and bolt action, intercepting only the
-- projectile launch so each sample sees exactly the same target.
local function themes(a,b,staff,equip)
	local o=staff(5)
	o.combat.sentient=nil
	equip(o)
	local bolt=a:getTalentFromId(a.T_CHANNEL_STAFF)
	local level=a.talents[bolt.id]
	a.talents[bolt.id]=1
	local target,fire,sound=rawget(a,"getTarget"),rawget(a,"projectile"),rawget(game,"playSoundNear")
	local observed={}
	game.playSoundNear=function() end
	a.projectile=function(_,tg,x,y,kind,damage,fx)
		assert(tg.display.particle and tg.display.trail and fx.type and damage>0)
		observed[kind]=(observed[kind] or 0)+1
	end
	for i,theme in ipairs(Staff.order) do
		local done=false
		local co=coroutine.create(function() done=true end)
		local chat=require("engine.Chat").new("command-staff",o,a,{version=o,state={},co=co})
		local answers=chat.chats.welcome.answers
		assert(chat.chats.welcome.text:find("35%",1,true))
		assert(#answers==#Staff.order+1 and answers[i][1]:find(Staff.name(theme),1,true))
		answers[i].action()
		assert(done and o.flavor_name==theme)
		local kinds=Staff.types(o)
		for _,kind in ipairs(S.types) do
			near(a.staff_attunement_more[kind] or 0,Staff.contains(kinds,kind) and 35 or 0)
		end
		a.getTarget=function() return nil end
		rng.seed(320+i)
		local control=rng.float(0,1)
		rng.seed(320+i)
		assert(bolt.info(a,bolt) and not bolt.action(a,bolt))
		near(rng.float(0,1),control)
		a.getTarget=function() return b.x,b.y end
		observed={}
		for _=1,64 do assert(bolt.action(a,bolt)) end
		local n=0
		for _,kind in ipairs(kinds) do n=n+assert(observed[kind],theme.." missing "..kind) end
		assert(n==64 and o.flavor_name==theme)
	end
	a.getTarget,a.projectile,game.playSoundNear=target,fire,sound
	a.talents[bolt.id]=level
	-- A second choice is needed for penetration, but never narrows damage.
	o.command_staff.resists_pen=.5
	local co=coroutine.create(function() end)
	local chat=require("engine.Chat").new("command-staff",o,a,{version=o,state={},co=co})
	local focus=chat.chats[chat.chats.welcome.answers[1].jump]
	focus.answers[2].action()
	near(a.resists_pen.COLD,15)
	near(a.resists_pen.FIRE or 0,0)
	near(a.staff_attunement_more.COLD,35)
	near(a.staff_attunement_more.FIRE,35)
	equip(nil)
	print("[OH TEST] theme chat and bolts",#Staff.order,64*#Staff.order)
end

local function greater(a,staff,equip)
	local o=staff(5)
	local list=game.zone:getEgosList(game.level,"object","/data/general/objects/egos/staves.lua",o.__CLASSNAME)
	for _,e in ipairs(list) do
		if e.keywords and e.keywords.greater then game.zone:applyEgo(o,e,"object") break end
	end
	assert(o.wielder.spells_bonus_level==1 and not o.combat.is_greater)
	o:identify(true)
	assert(o:getTextualDesc(nil,a):toString():find(S.label("All learned spell levels","所有已学法术等级"),1,true))
	local known,unknown,attack=a.T_MANATHRUST,a.T_THROW_BOMB,a.T_ATTACK
	local def,passive=a:getTalentFromId(a.T_KEEN_SENSES),a:getTalentFromId(a.T_ALCHEMIST_PROTECTION)
	local was,raw=a.talents[def.id],a.talents[passive.id]
	a.talents[def.id],a.talents[passive.id]=2,2
	a:updateTalentPassives(passive.id)
	a:forceUseTalent(def.id,{ignore_energy=true,ignore_cd=true,no_talent_fail=true})
	assert(a:isTalentActive(def.id))
	local function check(rank)
		near(a:getTalentLevelRaw(known),5)
		near(a:getTalentLevel(known),(5+rank)*a:getTalentMastery(a:getTalentFromId(known)))
		near(a:getTalentLevel(unknown),0)
		near(a:getTalentLevel(attack),a:getTalentLevelRaw(attack)*a:getTalentMastery(a:getTalentFromId(attack)))
		near(a.resists.FIRE,passive.getResists(a,passive))
		near(a.compute_vals[assert(a:isTalentActive(def.id)).crit],def.getCriticalChance(a,def))
	end
	check(0)
	equip(o)
	check(1)
	local sustain=a:isTalentActive(def.id)
	o:commandStaff("DARKNESS","necrostaff",a)
	check(1)
	assert(sustain==a:isTalentActive(def.id))
	equip(nil)
	check(0)
	a:forceUseTalent(def.id,{ignore_energy=true,ignore_cd=true,no_talent_fail=true})
	if not raw then a:unlearnTalent(passive.id,2,true) end
	a.talents[def.id],a.talents[passive.id]=was,raw
	if raw then a:updateTalentPassives(passive.id) end
	-- Earlier multi-type MORE plus the old Greater prefix.
	local old=staff(5)
	old.staff_theme_version=nil
	old.combat.is_greater=true
	old.flavor_name,old.combat.element="starstaff","TEMPORAL"
	old.wielder.staff_attunement_more={LIGHT=34.25,DARKNESS=34.25,TEMPORAL=34.25,PHYSICAL=34.25}
	old.command_staff.resists_pen=.5
	old.wielder.resists_pen={LIGHT=22,DARKNESS=15,TEMPORAL=15,PHYSICAL=15}
	equip(old)
	assert(old:upgradeStaffAttunement(a))
	assert(not old:upgradeStaffAttunement(a))
	assert(old.flavor_name=="chronostaff" and not old.combat.is_greater)
	near(a.spells_bonus_level,1)
	near(a.staff_attunement_more.LIGHT,0)
	near(a.staff_attunement_more.TEMPORAL,35)
	near(a.resists_pen.LIGHT,7)
	near(a.resists_pen.TEMPORAL,15)
	equip(nil)
	near(a.spells_bonus_level,0)
	print("[OH TEST] Greater spell levels, passive, sustain and migration")
end

function T.run(a,b)
	local staff=equipment()
	local slot=a.INVEN_MAINHAND
	local hand=a:getInven(slot)
	local birth=assert(hand[1])
	local function equip(o)
		if hand[1] then a:onTakeoff(hand[1],slot,true,true) end
		hand[1]=o
		if o then a:onWear(o,slot,true,true) end
	end
	equip(nil)
	local t=a:getTalentFromId(a.T_MANATHRUST)
	local old=a.talents[t.id]
	a.talents[t.id]=5
	local mod=a:addTemporaryValue("inc_damage",{ARCANE=50})
	local function hit(mult)
		local p=P.getSkillPreview(a,b,t).max
		near(p.detail.ARCANE.more,mult)
		near(p.detail.ARCANE.inc,50)
		near(a:damDesc("ARCANE",t.getDamage(a,t)),p.raw.ARCANE)
		local life=b.life
		DT:get("ARCANE").projector(a,b.x,b.y,"ARCANE",t.getDamage(a,t),{crit_set=true,crit_power=1,oh_talent=t})
		near(life-b.life,p.total)
		return p.total
	end
	local raw=t.getDamage(a,t)
	local plain=hit(1)
	for i,m in ipairs({1.15,1.20,1.25,1.30,1.35}) do
		local o=staff(i)
		near(o.wielder.staff_attunement_more[o.combat.element],(m-1)*100)
		o:commandStaff("ARCANE","magestaff")
		o:commandStaff("ARCANE","magestaff")
		o:identify(true)
		local text=o:getTextualDesc(nil,a):toString()
		assert(text:find(S.label("Extra damage from attunement","调谐增伤（乘算）"),1,true))
		assert(text:find("+"..(10+5*i).."%",1,true))
		assert(o:descAttribute("COMBAT_ELEMENT"):find(Staff.name("magestaff"),1,true))
		equip(o)
		near(t.getDamage(a,t),raw)
		local actual=hit(m)
		near(actual,plain*m)
		near(a.staff_attunement_more.FIRE,(m-1)*100)
		o:commandStaff("FIRE","starstaff",a)
		near(hit(1),plain)
		near(a.staff_attunement_more.FIRE,(m-1)*100)
		equip(nil)
		near(a.staff_attunement_more.FIRE,0)
		print("[OH TEST] staff hit",i,raw,plain,actual,m)
	end

	local o=staff(5)
	o.wielder.inc_damage={FIRE=7,ARCANE=9}
	o.command_staff.resists_pen=.5
	o:commandStaff("FIRE","magestaff")
	o:commandStaff("PHYSICAL","starstaff")
	local other=staff(4)
	other:commandStaff("COLD","magestaff")
	o:identify(true)
	other:identify(true)
	local comparison=o:getTextualDesc({other},a):toString()
	for _,kind in ipairs({"COLD","LIGHT","FIRE"}) do assert(comparison:find(DT:get(kind).name,1,true)) end
	local w=o.wielder
	assert(not w.staff_attunement_more.ARCANE and not w.resists_pen.FIRE)
	near(w.inc_damage.FIRE,7)
	near(w.resists_pen.PHYSICAL,15)
	assert(not w.resists_pen.LIGHT)
	near(w.staff_attunement_more.DARKNESS,35)
	-- Old worn item sharing its inc_damage table with the actor's handle.
	local legacy=staff(5)
	legacy:commandStaff("ARCANE","magestaff")
	legacy.command_staff={inc_damage=1}
	legacy.wielder.staff_attunement_more=nil
	legacy.wielder.inc_damage={ARCANE=39,FIRE=7}
	equip(legacy)
	legacy:upgradeStaffAttunement(a)
	legacy:upgradeStaffAttunement(a)
	near(a.inc_damage.ARCANE,59)
	near(a.inc_damage.FIRE,7)
	near(a.staff_attunement_more.ARCANE,35)
	near(a.staff_attunement_more.COLD,35)
	equip(nil)
	near(a.inc_damage.ARCANE,50)
	near(a.staff_attunement_more.ARCANE,0)

	-- A worn pre-physical Necromancy staff must upgrade once, without stacking.
	local necro=staff(5)
	necro:commandStaff("DARKNESS","necrostaff")
	assert(#Staff.types(necro)==4 and Staff.contains(Staff.types(necro),"PHYSICAL"))
	necro.staff_theme_version=1
	necro.wielder.staff_attunement_more.PHYSICAL=nil
	equip(necro)
	near(a.staff_attunement_more.PHYSICAL or 0,0)
	necro:upgradeStaffAttunement(a)
	necro:upgradeStaffAttunement(a)
	near(a.staff_attunement_more.PHYSICAL,35)
	near(a.staff_attunement_more.DARKNESS,35)
	equip(nil)
	near(a.staff_attunement_more.PHYSICAL,0)
	local short=staff(5)
	short.twohanded=false
	short:commandStaff("ARCANE","magestaff")
	equip(short)
	local full=.35
	near(hit(1+full),plain*(1+full))
	local second=staff(5)
	second.twohanded=false
	second:commandStaff("ARCANE","magestaff")
	local off=a:getInven("OFFHAND")
	assert(not off[1])
	off[1]=second
	a:onWear(second,a.INVEN_OFFHAND,true,true)
	near(hit(1+2*full),plain*(1+2*full))
	a:onTakeoff(second,a.INVEN_OFFHAND,true,true)
	off[1]=nil
	near(hit(1+full),plain*(1+full))
	equip(nil)
	near(hit(1),plain)
	a:removeTemporaryValue("inc_damage",mod)
	themes(a,b,staff,equip)
	greater(a,staff,equip)
	a.talents[t.id]=old
	equip(birth)
	local src={staff_attunement_more={FIRE=25},damage_more={10},more_by_type={FIRE={20}}}
	local p=D.preview{source=src,base={FIRE=100},flat={FIRE=20},convert={FIRE={COLD=50}},more={20}}
	near(p.raw.COLD,60*1.1*1.2)
	near(p.raw.FIRE,60*1.1*1.2*1.2*1.25)
	near(D.preview{source=src,base={FIRE=100},dot=true,snapshot=true}.total,100)
	print("[OH TEST] staff attunement, uniques, legacy handles, short staves and conversion")
end
return T
