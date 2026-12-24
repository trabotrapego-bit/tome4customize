-- ToME4 Overhaul. GPL-3.0-or-later.
-- All numbers are unrounded until the UI. Percentages are in points.
local S = require "mod.class.combat.CombatScaling"
local D = {}
local EMPTY = {} -- read-only fallback for absent modifier collections
local function plus(t,k,v)
	if v and v ~= 0 then t[k] = (t[k] or 0)+v end
end
local function add(t, values, scale)
	if not values then return end
	for k,v in pairs(values) do
		if type(v) == "number" then plus(t,k,v*(scale or 1)) end
	end
end
local function stat(t,k)
	return t and ((t.all or 0)+(k ~= "all" and t[k] or 0)) or 0
end
local function product(list,bonusesOnly)
	local result = 1
	if not list then return result end
	for _,v in ipairs(list) do
		if not bonusesOnly or v>0 then result = result * math.max(0,1+v/100) end
	end
	return result
end
local function classification(list, actor)
	local n = 0
	if list and actor and actor.type and actor.checkClassification then
		for k,v in pairs(list) do if actor:checkClassification(tostring(k)) then n=math.max(n,v) end end
	end
	return n
end

-- Each stage consumes a frozen input. Outputs never feed other rules in the same stage.
local function stage(input, rules, gain, steps, phase)
	local out = {}
	for k,value in pairs(input) do
		local row = rules[k]
		if row and next(row) then
			local sum = 0
			for _,pct in pairs(row) do sum = sum + math.max(0,pct) end
			local denom = math.max(100,sum)
			plus(out,k,value*math.max(0,1-sum/denom))
			for dest,pct in pairs(row) do
				local ratio=math.max(0,pct)/denom
				plus(out,dest,value*ratio)
				if steps and ratio>0 then steps[#steps+1]={phase=phase,from=k,to=dest,percent=100*ratio,amount=value*ratio} end
			end
		else
			-- 100% retained, exactly the same input and addition order.
			plus(out,k,value)
		end
		local gain_row = gain and gain[k]
		if gain_row then
			for dest,pct in pairs(gain_row) do
				plus(out,dest,value*pct/100)
				if steps then steps[#steps+1]={phase=phase,from=k,to=dest,percent=pct,amount=value*pct/100,gain=true} end
			end
		end
	end
	return out
end
local function secondary(c,base,steps)
	local s,w,b = c.source or EMPTY,c.weapon or EMPTY,c.ammo or EMPTY
	local r,gains = {},{}
	for k in pairs(base) do
		local row = {}
		r[k] = row
		if k == c.kind then add(row,w.convert_damage) add(row,b.convert_damage) end
		if s.all_damage_convert then plus(row,s.all_damage_convert,s.all_damage_convert_percent) end
		if k=="FIRE" and s.fire_convert_to then plus(row,s.fire_convert_to[1],s.fire_convert_to[2]) end
		if k=="LIGHT" and s.darkest_light_mastery then plus(row,"DARKNESS",100*s.darkest_light_mastery) end
		if s.darklight then plus(row,"LIGHT",50*s.darklight) plus(row,"DARKNESS",50*s.darklight) end
		gains[k]={}
		for _,item in ipairs({s,w,b}) do
			add(row,item.damage_conversion and item.damage_conversion[k])
			add(gains[k],item.damage_gain and item.damage_gain[k])
		end
		add(gains[k],c.gain and c.gain[k])
		add(row,c.convert and c.convert[k])
	end
	if s.elemental_mastery or s.twilight_mastery then
		local out={}
		local keys=s.elemental_mastery and {"FIRE","COLD","LIGHTNING","ARCANE"} or {"LIGHT","DARKNESS"}
		for _,v in pairs(base) do
			for _,k in ipairs(keys) do plus(out,k,v*(s.elemental_mastery or s.twilight_mastery)) end
		end
		return out
	end
	return stage(base,r,gains,steps,"equipment")
end

function D.flats(s,w,b,ranged)
	local flat={}
	local name = ranged and "ranged_project" or "melee_project"
	for _,item in ipairs({s,w or EMPTY,b or EMPTY}) do
		for k,v in pairs(item[name] or EMPTY) do
			-- Composite on-hit projectors still own their utility effects.
			if S.simple[k] and type(v)=="number" and v>0 then plus(flat,k,v) end
		end
		add(flat,item.added_damage)
	end
	return flat
end

local function situational(c)
	local s,t=c.source,c.target
	if not s or not t or s==t or c.dot or c.reflected or not t.x or not game or not game.level then return 0 end
	local bonus=0
	local dark=game.level.map:checkAllEntities(t.x,t.y,"creepingDark")
	if dark and dark.summoner==s and not dark.projecting then bonus=dark.damageIncrease or 0 end
	if s.__is_actor and s:knowTalent(s.T_BACKSTAB) then
		local count=0
		for id in pairs(t.tmp) do
			local sub=t.tempeffect_def[id].subtype
			if sub.stun or sub.blind or sub.pin or sub.disarm or sub.cripple or sub.confusion or sub.silence then count=count+1 end
		end
		bonus=bonus+s:callTalent("T_BACKSTAB","getDamageBoost")*math.min(count,3)
	end
	return bonus
end
function D.increase(c,k)
	local s,t = c.source or {},c.target
	local inc = s.combatGetDamageIncrease and s.inc_damage and s:combatGetDamageIncrease(k) or stat(s.inc_damage,k)
	for _,v in ipairs(c.increased or EMPTY) do inc=inc+v end
	for _,v in ipairs(c.reduced or EMPTY) do inc=inc-v end
	for _,item in ipairs({c.weapon or EMPTY,c.ammo or EMPTY,c.talent or EMPTY}) do inc=inc+stat(item.damage_increased,k) end
	inc=inc+stat(s.damage_increased,k)+stat(c.inc,k)+classification(s.inc_damage_actor_type,t)
	if c.weapon then inc=inc+classification(c.weapon.inc_damage_type,t) end
	if c.ammo then inc=inc+classification(c.ammo.inc_damage_type,t) end
	if s.demonblood_dam and s.getVim then inc=inc+s.demonblood_dam*s:getVim() end
	if t then
		if S.active(t.blind) or S.active(t.dazzled) then inc=inc+(s.blind_inc_damage or 0) end
		if S.active(t.sleep) then inc=inc+(s.night_terror or 0) end
		if s.lucid_dreamer and t:hasEffect(t.EFF_INSOMNIA) then inc=inc+s.lucid_dreamer end
		if k=="MIND" and t.hasEffect then
			local link=t:hasEffect(t.EFF_MIND_LINK_TARGET)
			if link and (link.src==s or link.src==s.summoner) then inc=inc+link.power end
		end
		if s.is_nature_summon then inc=inc+(t.inc_nature_summon or 0) end
		if s.necrotic_minion then inc=inc+(t.inc_necrotic_minions or 0) end
	end
	return inc
end
-- Both hands contribute to one attunement multiplier, after conversion.
function D.staffMultiplier(s,k)
	return math.max(0,1+stat(s.staff_attunement_more,k)/100)
end
-- Only positive actor modifiers pass to summons. Local attack modifiers,
-- penalties, and the summoner's own skill and equipment hooks stay local.
local function actorMore(s,k,inheriting)
	local staff=D.staffMultiplier(s,k)
	return product(s.damage_more,inheriting)*product(s.more_by_type and s.more_by_type[k],inheriting)
		*(inheriting and math.max(1,staff) or staff)
end

-- Follow the live owner chain so permanent companions and existing saves
-- respond to gear changes. Never reapply a self-clone's copied equipment.
function D.inheritedMore(s,k)
	local owner=s.summoner
	if type(owner)~="table" or owner==s then return 1 end
	local value,seen=1,nil
	while type(owner)=="table" do
		if owner==s or seen and seen[owner] then break end
		if s.oh_more_copied_from~=owner then value=value*actorMore(owner,k,true) end
		if not owner.summoner then break end
		seen=seen or {}
		seen[s]=true
		s,owner=owner,owner.summoner
	end
	return value
end

function D.more(c,k)
	local s=c.source or {}
	local inherited=D.inheritedMore(s,k)
	local v=product(c.more)*actorMore(s,k)*inherited
	for _,item in ipairs({c.weapon or EMPTY,c.ammo or EMPTY,c.talent or EMPTY}) do
		v=v*product(item.damage_more)*product(item.more_by_type and item.more_by_type[k])
	end
	for _,less in ipairs(c.less or EMPTY) do v=v*math.max(0,1-less/100) end
	if S.active(s.dazed) then v=v*.5 end
	if S.active(s.stunned) then v=v*.5 end
	if s.invisible_damage_penalty then v=v*math.max(0,1-s.invisible_damage_penalty/(s.invisible_damage_penalty_divisor or 1)) end
	return v*math.max(0,1-(s.numbed or 0)/100)*math.max(0,1-(s.generic_damage_penalty or 0)/100),inherited
end
function D.offence(c)
	local s,t=c.source or {},c.target or {}
	local raw={}
	add(raw,c.base)
	if not c.dot then add(raw,c.flat,c.flatScale) end
	for k,v in pairs(raw) do raw[k]=v*(c.effectiveness or 1) end
	local converted,steps=raw,{}
	if not c.dot and not c.fixed then
		local talent=c.talent or EMPTY
		converted=stage(raw,c.skillConvert or talent.damage_conversion or EMPTY,c.skillGain or talent.damage_gain,steps,"skill")
		converted=secondary(c,converted,steps)
	end
	local result,detail={},{}
	local bonus=situational(c)
	for k,v in pairs(converted) do
		local inc=c.snapshot and 0 or D.increase(c,k)+bonus
		local more,inherited=1,1
		if not c.snapshot then more,inherited=D.more(c,k) end
		local crit=c.dot and 1 or c.crit or 1
		crit=1+(crit-1)*(1-math.min(100,t.ignore_direct_crits or 0)/100)
		local hit=math.max(0,v*(1+inc/100)*more*crit)
		detail[k]={base=v,inc=inc,more=more,inherited_more=inherited,crit=crit,raw=hit}
		plus(result,k,hit)
	end
	if not c.dot and (c.shift or t.damage_taken_as) then result=stage(result,c.shift or t.damage_taken_as,nil,steps,"taken") end
	return result,detail,steps
end

function D.reduction(armour,hit,monster,extra)
	if hit<=0 then return 0 end
	return math.min(monster and .75 or .9,math.max(0,armour/(armour+10*hit)+(extra or 0)/100))
end
function D.resist(res,pen)
	return res>0 and math.max(0,res-math.max(0,pen)) or res
end
function D.resistance(t,k)
	local cap=math.min(S.maxResist,(t.resists_cap and t.resists_cap.all or S.resistCap)+(t.resists_cap and t.resists_cap[k] or 0))
	local raw=stat(t.resists,k)
	return math.max(-100,math.min(raw,cap)),cap,raw
end
function D.mitigate(c,k,hit)
	local s,t=c.source or {},c.target or {}
	local amount,dr,pen=hit,0,0
	if k=="PHYSICAL" and not c.dot then
		local armour=c.armour or (t.combatArmor and S.armourValue(t:combatArmor(),c.apr,t:combatArmorHardiness())) or 0
		dr=D.reduction(armour,hit,c.monster or (t.__is_actor and not S.playerSide(t)),t.physical_reduction)
		amount=hit*(1-dr)
	end
	if not c.dot then
		pen=s.combatGetResistPen and s:combatGetResistPen(k) or stat(s.resists_pen,k)
		if k=="ARCANE" and s.knowTalent and s:knowTalent(s.T_AURA_OF_SILENCE) then pen=pen+s:combatGetResistPen("NATURE") end
		local dom=t.hasEffect and t:hasEffect(t.EFF_DOMINATED)
		if dom and dom.src==s then pen=pen+(dom.resistPenetration or 0) end
		if S.active(t.sleep) then pen=pen+(s.night_terror or 0) end
		if S.active(s.ignore_enemy_resist) then pen=100 end
	end
	local res=D.resist(t.combatGetResist and t:combatGetResist(k) or D.resistance(t,k),pen)
	amount=amount*(1-res/100)
	amount=amount*(1-math.min(t.resists_cap_actor_type or 90,classification(t.resists_actor_type,s))/100)
	if s==t then amount=amount*(1-stat(t.resists_self,k)/100) end
	local flat=stat(t.flat_damage_armor,k)
	if t.flat_damage_armor and t.knowTalent and t:knowTalent(t.T_STONE_FORTRESS) and not t.stone_fortress_active and k~="PHYSICAL" and s.hasEffect and s:hasEffect(s.EFF_STONE_VINE) then
		flat=flat+t:combatArmor()*t:callTalent(t.T_STONE_FORTRESS,"getPercent")/200
	end
	amount=math.max(0,amount-flat)*(1+((t.shock_taken or 0)+(t.increased_taken or 0))/100)*product(t.taken_more)
	if k=="PHYSICAL" and t.knowTalent and t:knowTalent(t.T_ROLL_WITH_IT) and not S.active(t.never_move) then
		amount=amount*t:callTalent(t.T_ROLL_WITH_IT,"getMult")
	end
	local cap=t.flat_damage_cap and (t.flat_damage_cap[k] or t.flat_damage_cap.all)
	if cap and cap>0 then amount=math.min(amount,cap*t.max_life/100) end
	if t.resists and t.resists.absolute then amount=amount*(1-math.min(t.resists_cap and t.resists_cap.absolute or 70,t.resists.absolute)/100) end
	if S.active(t.invulnerable) and not S.active(s.ignore_invulnerability) then amount=0 end
	return math.max(0,amount),dr,res,pen
end
function D.preview(c)
	local raw,detail,steps=D.offence(c)
	local result={raw=raw,detail=detail,steps=steps,parts={},total=0}
	for k,v in pairs(raw) do
		local n,dr,res,pen=D.mitigate(c,k,v)
		result.parts[k]={amount=n,dr=dr,res=res,pen=pen}
		result.total=result.total+n
	end
	return result
end
-- Dispatch the attack once, then let the game run its ward and talent hooks
-- between the two pure stages. Shared state is scoped to this target only.
function D.resolve(c,dispatch,onMitigated)
	if not dispatch then return D.preview(c) end
	local parts,info,steps=D.offence(c)
	local keys,total,commit={},0,{}
	if S.tracing() then
		S.trace("strike",c.source and c.source.uid,c.target and c.target.uid,c.talent and c.talent.id,c.dot,c.crit,c.effectiveness or c.flatScale)
		for k,v in pairs(c.base or {}) do S.trace("base",k,v) end
		for k,v in pairs(c.flat or {}) do S.trace("added",k,v) end
		for _,step in ipairs(steps) do S.trace(step.gain and "gain" or "convert",step.phase,step.from,step.to,step.percent,step.amount) end
		S.sources(c.source)
		S.sources(c.target)
	end
	for k in pairs(parts) do keys[#keys+1]=k end
	table.sort(keys)
	for _,k in ipairs(keys) do
		if c.target and c.target.dead then break end
		local d=info[k] or {}
		if d.inherited_more and d.inherited_more~=1 then S.trace("summoner_more",k,d.inherited_more) end
		S.trace("out",k,d.base,d.inc,d.more,d.crit,parts[k])
		local result=dispatch(k,parts[k])
		if type(result)=="function" then commit[#commit+1]=result else total=total+(result or 0) end
	end
	if onMitigated then onMitigated(parts) end
	for _,apply in ipairs(commit) do
		if c.target and c.target.dead then break end
		total=total+(apply() or 0)
	end
	return total
end
return D
