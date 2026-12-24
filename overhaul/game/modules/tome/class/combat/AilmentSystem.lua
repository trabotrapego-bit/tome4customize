-- ToME4 Overhaul. GPL-3.0-or-later.
-- Percentages are in points. Immunities are fractions. No HP or damage enters
-- the application roll. The hit snapshot is only read to initialise a DoT.
local S = require "mod.class.combat.CombatScaling"
local A = {
	order={"stun","freeze","electrocute","pin","knockback","silence","confusion","disarm","sleep","blind","fear","stone","slow"},
	effects={STUNNED="stun",DAZED="daze",BURNING_SHOCK="flameshock",FROZEN="freeze",ELECTROCUTED="electrocute",
		PINNED="pin",FROZEN_FEET="frozen_feet",SILENCED="silence",CONFUSED="confusion",DISARMED="disarm",
		SLEEP="sleep",BLINDED="blind",TERRIFIED="fear",STONED="stone",SLOW="slow",
		BURNING="ignite",CUT="bleed",POISONED="poison",SHOCKED="shock"},
	hard={GLOOM_STUNNED=true,stun=true,daze=true,flameshock=true,freeze=true,electrocute=true,sleep=true,stone=true},
	cross={physical="OFFBALANCE",magical="SPELLSHOCKED",mental="BRAINLOCKED"},
	names={},
}
for name,key in pairs(A.effects) do A.names[key]=name end
local eps=1e-9
local schools={physical="combatPhysicalpower",magical="combatSpellpower",mental="combatMindpower"}
local saves={physical="combatPhysicalResist",magical="combatSpellResist",mental="combatMentalResist"}
local defaults={silence="mental",sleep="mental",confusion="mental",fear="mental",stone="magical",electrocute="magical",shock="magical"}
local immuneKeys={ignite="burn",bleed="cut",daze="stun",flameshock="stun",frozen_feet="pin",pull="knockback"}
local function protected(a) return a.player or (a.rank or 1)>=3.5 end
local function clamp(v) return v==true and 1 or math.max(0,math.min(1,v or 0)) end
local function talent(src,t)
	if type(t)=="table" then return t end
	if t and src and src.getTalentFromId then return src:getTalentFromId(t) end
end
function A.definition(a,id)
	if type(id)=="table" then return id end
	local name=A.names[id] or id:gsub("^EFF_","")
	local defs=a and a.tempeffect_def
	return defs and defs["EFF_"..name] or {name=name,type=defaults[A.effects[name] or id] or "physical",subtype={}}
end
function A.getPower(source,c)
	c=c or {}
	local t=talent(source,c.talent or source and source.__talent_running)
	local school=c.school or (t and (t.ailment_school or (t.is_mind and "mental") or (t.is_spell and "magical")))
		or c.fallback or "physical"
	if school=="spell" then school="magical" elseif school=="mind" then school="mental" end
	local f=source and source[schools[school]]
	return f and f(source) or 0,school
end
function A.getSave(a,effect)
	local e=A.definition(a,effect)
	local f=a and a[saves[e.type]]
	return f and f(a) or 0,e.type
end
function A.getThreshold() return S.ailmentThreshold end
-- B: X% chance of an extra full meter, plus X points on every eligible hit.
-- Keep half points and fractional saves. rng.percent truncates to an integer.
function A.getRate(power,save)
	return math.max(0,math.min(100,50+(power-save)*50/S.ailmentDifferenceScale))
end
function A.rollBonus(rate)
	return rng.float(0,100)<rate
end
-- The mean is for inspection only. Never add it to the live meter.
function A.getBuildup(power,save,immunity)
	local rate=A.getRate(power,save)
	local base=2*S.ailmentThreshold*rate/100
	return base*(1-clamp(immunity)),base,rate
end
-- Only the current hit after immunity can overflow. Old progress never adds tiers.
function A.getCrossTierDuration(amount)
	local overflow=amount-S.ailmentThreshold
	return math.max(0,math.floor((overflow+eps)/S.crossTierStep))
end
function A.canCrossTier(effect,c)
	c=c or {}
	local e=A.definition(c.target,effect)
	return A.cross[e.type]~=nil and c.cross==true and e.name~="BURNING" and e.name~="POISONED" and not (c.forced or e.no_ct_effect or
		c.no_ct_effect or c.params and c.params.no_ct_effect or e.subtype and e.subtype["cross tier"])
end
function A.immunity(a,k,e)
	if not a then return 0 end
	e=e or A.definition(a,k)
	if S.active(a.status_effect_immune) or S.active(a.negative_status_effect_immune) or S.active(a.invulnerable) then return 1 end
	local group=e.type=="magical" and "spell" or e.type
	if group and S.active(a[group.."_negative_status_effect_immune"]) then return 1 end
	local id=immuneKeys[k] or k
	if id=="teleport" and S.active(a.encased_in_ice) then return 1 end
	if id=="pin" and (S.active(a.levitation) or S.active(a.fly)) or id=="knockback" and S.active(a.never_move) then return 1 end
	local v=clamp(a[id.."_immune"])
	if k=="GLOOM_STUNNED" then v=math.max(v,a.stun_immune or 0) end
	if k=="freeze" or k=="electrocute" then v=math.max(v,a.stun_immune or 0) end
	for sub,flag in pairs(e.subtype or {}) do
		if flag and (sub=="poison" or sub=="disease" or sub=="cut" or sub=="confusion" or sub=="sleep"
			or sub=="fear" or sub=="blind" or sub=="pin" or sub=="stun" or sub=="slow" or sub=="silence"
			or sub=="disarm" or sub=="stone") then v=math.max(v,a[sub.."_immune"] or 0) end
	end
	return clamp(v+(a.all_bad_immune or 0))
end
local function guarded(a,k)
	return A.hard[k] and a and (a.oh_hard or (a.oh_protect or 0)>0)
end
function A.preview(c)
	local a=c.target
	local e=A.definition(a,c.effect)
	local k=A.effects[e.name] or c.key or e.name
	local power,school=A.getPower(c.source,c)
	local save,group=A.getSave(a,e)
	local immune=A.immunity(a,k,e)
	local amount,base,rate=A.getBuildup(power,save,immune)
	local current=not c.direct and a and a.oh_control and a.oh_control[k]
	local n=current and current.value or 0
	local blocked=immune>=1 or guarded(a,k) or c.missed or c.reflected or c.dot or (a and a.dead)
	local ct=c.direct or A.canCrossTier(e,c) and A.cross[group] or nil
	local low,high,chance,hits=0,0,0,nil
	if blocked or c.forced then
		amount=0
		if not blocked and c.forced then chance,hits=100,1 end
	elseif rate>0 then
		low=S.ailmentThreshold*rate/100*(1-immune)
		high=S.ailmentThreshold*(100+rate)/100*(1-immune)
		if rate==100 then low=high end
		if n+low+eps>=S.ailmentThreshold then chance=100
		elseif n+high+eps>=S.ailmentThreshold then chance=rate end
		hits=math.max(1,math.ceil((S.ailmentThreshold-n-eps)/low))
	end
	-- Only the bonus outcome can exceed a full meter. At 100% it is certain.
	local turns=ct and A.getCrossTierDuration(high) or 0
	local tierChance=turns>0 and rate or 0
	if c.direct then chance,hits=tierChance,nil end
	return {effect=e.name,key=k,school=school,power=power,group=group,save=save,difference=power-save,
		immune=immune,amount=amount,base=base,rate=rate,low=low,high=high,chance=chance,
		current=n,hits=hits,ready=chance==100,blocked=not not blocked,
		cross=ct,turns=turns,tierChance=tierChance,forced=c.forced,direct=not not c.direct}
end
local function changed(a)
	a.oh_ui_rev=(a.oh_ui_rev or 0)+1
	a.changed=true
end
local function advance(a,k,amount)
	if amount<=0 then return false,0 end
	local list=a.oh_control or {}
	a.oh_control=list
	local total=(list[k] and list[k].value or 0)+amount
	local ready=total+eps>=S.ailmentThreshold
	if ready then list[k]=nil else list[k]={idle=0,value=total} end
	changed(a)
	return ready,ready and 0 or total
end
-- This low-level operation also serves deterministic UI fixtures.
function A.addBuildup(a,k,amount)
	if guarded(a,k) then return false,0 end
	return advance(a,k,amount*(1-A.immunity(a,k)))
end
local function firstAttempt(event,key)
	if not event then return true end
	if event.missed or event.suppressed then return false end
	event.seen=event.seen or {}
	if event.seen[key] then return false end
	event.seen[key]=true
	return true
end
local function roll(r)
	if r.high<=0 then return end
	r.bonus=r.rate==100 or A.rollBonus(r.rate)
	r.amount=r.bonus and r.high or r.low
	if not r.bonus then r.turns=0 end
end
local function reserve(c)
	local a=c.target
	local r=A.preview(c)
	if not firstAttempt(c.event,r.key) then return end
	roll(r)
	if r.amount>0 then
		local ready,total=advance(a,r.key,r.amount)
		r.ready=ready
		local e=A.definition(a,c.effect)
		if not ready and e.desc and not e.hide and game and game.logSeen and a.getName then
			game.logSeen(a,S.label("%s gains %s buildup of %s (%s total).","%s 的%s累积 +%s（当前 %s）。"),
				a:getName():capitalize(),e.desc,S.ailmentPercent(r.amount),S.ailmentPercent(total))
		end
	end
	S.trace("ailment",c.source and c.source.uid,a.uid,r.effect,r.school,r.power,r.group,r.save,
		r.base,r.immune,r.amount,r.current,r.ready,r.cross,r.turns,r.rate,r.bonus)
	if r.ready then return r end
end
function A.crossTier(a,src,name,dur)
	if dur<=0 or not name or a.dead or S.active(a.invulnerable) then return end
	local id="EFF_"..name
	local old=a.tmp and a.tmp[id]
	if old and old.dur>=dur then return end
	S.trace("cross-tier",a.uid,name,dur)
	a:setEffect(id,dur,{src=src,no_ct_effect=true,oh_cross_tier=true})
end
-- A few original actions explicitly call for a tier effect, without a parent
-- timed effect. Compute the surplus once, without storing tier progress.
function A.directTier(a,src,name,school,event)
	if not src or src==a or not a or a.dead or event and (event.missed or event.suppressed) then return end
	local e=A.definition(a,name)
	if A.cross[e.type]~=name or e.no_ct_effect then return end
	if not firstAttempt(event,name) then return end
	local r=A.preview{source=src,target=a,effect=e,school=school,direct=name}
	roll(r)
	A.crossTier(a,src,name,r.turns)
end
function A.finish(a,p)
	local r=p.oh_pending_tier
	p.oh_pending_tier=nil
	if r then A.crossTier(a,r.src,r.name,r.turns) end
end
local function prepare(a,p,r,src)
	p.apply_power=nil
	p.apply_save=nil
	if A.hard[r.key] then
		p.dur=math.min(p.dur,protected(a) and 1 or 3)
		p.oh_hard=true
	end
	if r.turns>0 then p.oh_pending_tier={name=r.cross,turns=r.turns,src=src} end
end
-- Keep one ticket per application, never in a save, orig_params or copied effect.
local tickets=setmetatable({},{__mode="k"})
function A.apply(c)
	local a=c.target
	if not a or not c.source or a==c.source or a.dead or not a.setEffect or (c.duration or 1)<=0 then return false end
	local e=A.definition(a,c.effect)
	if e.subtype and e.subtype["cross tier"] then return false end
	local r=reserve(c)
	if not r then return false end
	local p={}
	for key,v in pairs(c.params or {}) do p[key]=v end
	p.src=p.src or c.source
	tickets[p]=r
	local id="EFF_"..r.effect
	a:setEffect(id,c.duration or 1,p,c.silent)
	tickets[p]=nil
	return a:hasEffect(id) and true or false
end
function A.removed(a,id)
	if a.oh_hard==id then
		a.oh_hard=nil
		if protected(a) then a.oh_protect=S.protection end
	end
end
function A.tick(a)
	if next(a.oh_control or {}) or (a.oh_protect or 0)>0 then changed(a) end
	if (a.oh_protect or 0)>0 then a.oh_protect=a.oh_protect-1 end
	for k,e in pairs(a.oh_control or {}) do
		e.idle=e.idle+1
		if e.idle>S.ailmentDecayDelay then e.value=e.value-S.ailmentDecay end
		if e.value<=eps then a.oh_control[k]=nil end
	end
end

-- The projector, not the post-conversion damage vector, grants eligibility.
-- Third field is the v1.7.6 application site's cross-tier permission.
A.types={
	TOXIC_TRAP={base="NATURE",school="physical",{"STUNNED",4,true},{"POISONED",4}},
	FLASH_TRAP={base="PHYSICAL",school="physical",{"BLINDED",3,true},{"DAZED",3,true}},
	SHADOW_BLIND={base="DARKNESS",school="mental",{"BLINDED",3,true}},
	DUSK_BLIND={base="DARKNESS",school="magical",{"BLINDED",4,true}},
	SEARING_LIGHT={base="LIGHT",school="magical",{"DAZED",3,true,"searing_daze"},{"BLINDED",3,true,"searing_blind"},{"ILLUMINATION",1,false,"illumination"}},
	KINETIC_BEAM={base="PHYSICAL",school="mental",tier="OFFBALANCE",{"STUNNED",2,true,"telekinesis"}},
	BRAIN_FREEZE={base="COLD",school="mental",tier="BRAINLOCKED"},
	STATIC_FIELD={base="LIGHTNING",school="mental",tier="OFFBALANCE"},
	MIND_STUN={base="MIND",school="mental",{"STUNNED",3,true}},
	PHYSICAL_STUN={base="PHYSICAL",school="magical",{"STUNNED",2,true}},
	SCOUNDREL_STRIKE={base="PHYSICAL",school="physical",{"SCOUNDREL",5}},
	LACERATING_STRIKE={base="PHYSICAL",school="physical",{"CUT",8}},
	LACERATING_WOUND={base="PHYSICAL",school="physical",{"CUT",8},{"SCOUNDREL",5}},
	MARKING_SHOT={base="PHYSICAL",weapon=true,{"MARKED",5}},
	MARKING_BLEED={base="PHYSICAL",weapon=true,{"MARKED",5},{"CUT",8}},
	BLEEDING_SHOT={base="PHYSICAL",weapon=true,{"CUT",8}},
	PINNING_SHOT={base="PHYSICAL",weapon=true,{"PINNED",3,true},{"PIN_DOWN",3},{"MARKED",5}},
	FRAGMENT_SHOT={base="PHYSICAL",weapon=true,{"CRIPPLE",3,true},{"MARKED",5}},
	SCATTER_SHOT={base="PHYSICAL",weapon=true,{"STUNNED",3},{"MARKED",5}},
	WEAPON_STUN={base="PHYSICAL",school="physical",{"STUNNED",3,true}},
	ICE={base="COLD",school="magical",{"FROZEN",2,true},{"WET",3,true,"wet"}},
	ICE_SLOW={base="COLD",school="magical",{"SLOW",3},{"FROZEN",2,true}},
	ICE_STORM={base="COLD",school="magical",{"FROZEN",2,true}},
	GLACIAL_VAPOUR={base="COLD",school="magical",{"FROZEN",2,true,"if_wet"}},
	FIREBURN={base="FIRE",factor=.5,school="magical",{"BURNING",5}},
	FIRE_STUN={base="FIRE",factor=.5,school="magical",{"BURNING",5},{"BURNING_SHOCK",3,true}},
	POISON={base="NATURE",factor=1/1.8,{"POISONED",4}},
	BLEED={base="PHYSICAL",factor=.4,{"CUT",8}},
	SPLIT_BLEED={base="PHYSICAL",factor=.4,{"CUT",8}},
	PHYSICALBLEED={base="PHYSICAL",{"CUT",8}},
	LIGHTNING_DAZE={base="LIGHTNING",school="magical",{"DAZED",3,true,"daze"},{"SHOCKED",4,false,"shock"}},
	LIGHTNING_ARC={base="LIGHTNING",school="magical",{"SHOCKED",4},{"ELECTROCUTED",3},{"DAZED",3,true,"daze"}},
}
-- Weapon talents select a compound type before adding damage. Keep the
-- weapon's base element and leave already-specialised ammunition alone.
-- An explicitly trained attack replaces the default physical attack before
-- projection. Never inspect gear proc chances or post-conversion components.
function A.basicType(a,t,kind)
	if kind~="PHYSICAL" or t and t.id~="T_ATTACK" and t.id~="T_SHOOT" then return kind end
	local bleed=a:knowTalent(a.T_LACERATING_STRIKES)
	if a:knowTalent(a.T_SCOUNDREL) then return bleed and "LACERATING_WOUND" or "SCOUNDREL_STRIKE" end
	return bleed and "LACERATING_STRIKE" or kind
end
function A.shotType(a,dst,t,kind)
	if kind~="PHYSICAL" then return kind end
	local id=t and t.id or "T_SHOOT"
	if id=="T_PIN_DOWN" then return "PINNING_SHOT" end
	if id=="T_FRAGMENTATION_SHOT" then return "FRAGMENT_SHOT" end
	if id=="T_SCATTER_SHOT" then return "SCATTER_SHOT" end
	if id~="T_STEADY_SHOT" and id~="T_SHOOT" and id~="T_HEADSHOT" then return kind end
	local mark=id=="T_STEADY_SHOT" or id=="T_SHOOT" and (a:knowTalent(a.T_MASTER_MARKSMAN) or a.mark_steady)
	local bleed=dst and dst.life>=dst.max_life*.9 and a:knowTalent(a.T_FIRST_BLOOD)
	if mark then return bleed and "MARKING_BLEED" or "MARKING_SHOT" end
	return bleed and "BLEEDING_SHOT" or A.basicType(a,t,kind)
end
function A.enabled(spec,a,options)
	local flag=spec[4]
	if flag=="searing_daze" or flag=="searing_blind" then
		return not a or not a:hasProc(flag) and not a:hasEffect("EFF_"..spec[1])
	end
	if flag=="illumination" then return options and options.illumination end
	if flag=="telekinesis" then return options and options.telekinesis end
	if flag=="if_wet" then return a and a.hasEffect and a:hasEffect(a.EFF_WET) end
	if flag=="wet" then return options and options.do_wet end
	if flag=="daze" then return not options or (options.daze or 0)>0 end
	if flag=="shock" then return options and options.shock end
	return true
end
function A.dotValues(raw,dst)
	local phys=raw.PHYSICAL or 0
	return {BURNING={.2*(raw.FIRE or 0),5},POISONED={.2*(phys+(raw.NATURE or 0)),4},
		CUT={.3*phys,S.playerSide(dst) and 5 or 8}}
end
function A.afterHit(c,raw)
	local a,s=c.target,c.source
	local def=A.types[c.origin]
	if not def or not a or not s or a.dead or a==s or S.active(a.invulnerable) or not a.setEffect or c.dot or c.reflected then return end
	local opts=c.options or {}
	local event=c.event or {}
	local dots=A.dotValues(raw,a)
	if def.tier then A.directTier(a,s,def.tier,def.school,event) end
	for _,spec in ipairs(def) do
		if A.enabled(spec,a,opts) then
			local id,dur=spec[1],spec[2]
			local params={}
			if id=="SCOUNDREL" then params.power=s:callTalent(s.T_SCOUNDREL,"getCritPenalty")
			elseif id=="ILLUMINATION" then params=opts.illumination
			elseif id=="BLINDED" then dur=opts.dur or dur
			elseif dots[id] then
				params.power,dur=dots[id][1],dots[id][2]
				params.oh_snapshot=true
			elseif id=="FROZEN" then dur=opts.dur or dur params.hp=math.max(1,(a.max_life or 1)*.15)
			elseif id=="SLOW" then params.power=.2
			elseif id=="STUNNED" or id=="PINNED" or id=="PIN_DOWN" or id=="CRIPPLE" then
				dur=opts.dur or dur
				if id=="CRIPPLE" then params.speed=opts.speed end
			elseif id=="BURNING_SHOCK" then params.power=5
			elseif id=="DAZED" then dur=opts.daze_duration or dur
			elseif id=="SHOCKED" then dur=opts.shock or (a.player and 4 or 8) end
			local applied=A.apply{source=s,target=a,effect=id,duration=dur,params=params,talent=c.talent,
				school=c.school,fallback=def.school,cross=spec[3],event=event}
			if applied and id=="SCOUNDREL" then s:callTalent(s.T_SCOUNDREL,"disrupt",a) end
			if applied and c.origin=="SEARING_LIGHT" and id~="ILLUMINATION" then a:setProc(spec[4],true,7) end
			if applied and c.origin=="SHADOW_BLIND" then a:setTarget(nil) end
			if applied and id=="DAZED" and def.base=="LIGHTNING" and s.isTalentActive and s:isTalentActive(s.T_HURRICANE) then
				s:callTalent(s.T_HURRICANE,"do_hurricane",a)
			end
		end
	end
end

-- Legacy compound projectors can fan out to several base types and then
-- request a status. Keep the hit verdict and seen statuses local to that cast.
local projection
-- A passive after-hit callback cannot append an unmarked status to a basic
-- hit. A separate marked projectile cast from it opens its own event.
function A.onHitCallback(src,dst,fn,...)
	if not dst then return fn(...) end
	local prev=projection
	projection={source=src,x=dst.x,y=dst.y,markers={},passive=true}
	local ok,result=pcall(fn,...)
	projection=prev
	if not ok then error(result,0) end
	return result
end
function A.wrap(kind,fn,markers,school)
	return function(src,x,y,typ,dam,state)
		local prev=projection
		local frame={source=src,x=x,y=y,kind=kind,markers=markers,school=school,
			talent=type(state)=="table" and state.oh_talent or nil}
		projection=frame
		local ok,v,w=pcall(fn,src,x,y,typ,dam,state)
		projection=prev
		if not ok then error(v,0) end
		return v,w
	end
end
function A.projecting(src,x,y)
	local c=projection
	if c and not c.passive and c.source==src and c.x==x and c.y==y then return c end
end
function A.onEffect(a,e,p)
	if e.status~="detrimental" then return end
	local ticket=tickets[p]
	if ticket then
		tickets[p]=nil
		prepare(a,p,ticket,p.src)
		return
	end
	if e.subtype and e.subtype["cross tier"] then
		-- Derived effects never enter their own meter.
		p.apply_power=nil
		return not p.oh_cross_tier
	end
	local event=projection
	if event and (event.x~=a.x or event.y~=a.y or event.source==a) then event=nil end
	local src=p.src or p.oh_source or event and event.source
	if not src or src==a or p.oh_system then return end -- self costs and map bookkeeping
	if event and event.source~=src then event=nil end
	if event and (event.missed or event.suppressed or not (event.markers[e.name] or event.markers.dynamic)) then return true end
	if type(src)~="table" then return true end
	if not src.combatPhysicalpower and not src.combatSpellpower and not src.combatMindpower then
		src=src.summoner or src.owner
		if not src or src==a then return end
	end
	local c={source=src,target=a,effect=e,params=p,event=event,school=p.oh_school,
		talent=event and event.talent,fallback=event and event.school or p.oh_fallback,
		cross=p.oh_cross==true or p.apply_power~=nil,forced=p.oh_forced}
	local r=reserve(c)
	if not r then return true end
	prepare(a,p,r,src)
end
-- Instantaneous hostile actions without a timed effect (e.g. banishment)
-- have their own progress keys. Their original save class is explicit.
function A.action(a,src,key,group,school,cross)
	if not src or src==a then return true end
	if projection and projection.source==src and projection.x==a.x and projection.y==a.y and
		(projection.passive or projection.missed or projection.suppressed) then return false end
	local r=reserve{source=src,target=a,effect={name=key,type=group},fallback=school,cross=cross}
	if r and r.turns>0 then A.crossTier(a,src,r.cross,r.turns) end
	return r~=nil
end
function A.move(a,key,src,school,cross)
	local event=projection
	if event and (event.x~=a.x or event.y~=a.y) then event=nil end
	src=src or event and event.source
	if not src or src==a then return true end
	if event and not event.markers[key] then return false end
	local r=reserve{source=src,target=a,effect=key,event=event,talent=event and event.talent,
		fallback=school or event and event.school,cross=cross or event and event.markers[key]=="cross"}
	if not r then return false end
	A.crossTier(a,src,r.cross,r.turns)
	return true
end
-- Maintain independent durations. Expiring strong instances uncover weaker ones.
local function update(e)
	local instances=e.oh_instances
	-- A strongest-instance tie can change the stack limit (the source supplies
	-- extra_ailment_stacks) and damage ownership. Persist the insertion order.
	local sequence=e.oh_instance_sequence or 0
	for _,p in ipairs(instances) do
		if p.order then sequence=math.max(sequence,p.order) end
	end
	for _,p in ipairs(instances) do
		if not p.order then sequence=sequence+1; p.order=sequence end
	end
	e.oh_instance_sequence=sequence
	table.sort(instances,function(x,y)
		if x.power~=y.power then return x.power>y.power end
		return x.order<y.order
	end)
	e.power,e.dur=0,0
	local best=instances[1]
	local limit=1+(best and best.src and best.src.extra_ailment_stacks or 0)
	for i,p in ipairs(instances) do
		if i<=limit then e.power=e.power+p.power end
		e.dur=math.max(e.dur,p.dur)
	end
end
local function instance(e)
	return {power=e.power,dur=e.dur,src=e.src,snapshot=e.oh_snapshot,aggravated=e.aggravated}
end
function A.merge(a,old,new)
	old.oh_instances=old.oh_instances or {instance(old)}
	table.insert(old.oh_instances,instance(new))
	update(old)
	return old
end
function A.timeout(a,e,kind)
	local dt=require "engine.DamageType"
	local list=e.oh_instances or {instance(e)}
	local limit=1+(list[1] and list[1].src and list[1].src.extra_ailment_stacks or 0)
	for i,p in ipairs(list) do
		if i<=limit and not a.dead then
			local dam=p.power
			if kind=="PHYSICAL" and (p.aggravated or e.aggravated or e.moved) then dam=dam*2 end
			if kind=="NATURE" and a.purify_poison then a:heal(dam,p.src)
			else dt.defaultProjector(p.src or a,a.x,a.y,kind,dam,{oh_dot=true,oh_snapshot=p.snapshot,crit_set=true,crit_power=1}) end
		end
		p.dur=p.dur-1
	end
	e.moved=nil
	if e.oh_instances then
		for i=#list,1,-1 do if list[i].dur<=0 then table.remove(list,i) end end
		update(e)
		e.dur=e.dur+1 -- engine decrements after on_timeout
	end
end
return A
