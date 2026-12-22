-- ToME4 Overhaul. GPL-3.0-or-later.
local S=require "mod.class.combat.CombatScaling"
local H=require "mod.class.combat.HitCalculator"
local D=require "mod.class.combat.DamageCalculator"
local A=require "mod.class.combat.AilmentSystem"
local curves=require "mod.class.combat.TalentCurves"
local P={}
local L=S.label
curves.T_ATTACK={kind="weapon",low=1,high=1}
curves.T_SHOOT={kind="weapon",low=1,high=1,ranged=true}
curves.T_STUNNING_BLOW_ASSAULT={kind="weapon",low=.5,high=.7,count=2,origin="WEAPON_STUN"}
curves.T_FLAME={kind="FIRE",category="Spell",low=25,high=290,origin="FIREBURN"}
curves.T_STEADY_SHOT={kind="weapon",low=1,high=1.8,ranged=true}
curves.T_LIGHTNING.min=1/3
curves.T_CHAIN_LIGHTNING.min=1/3
function P.profile(t) return t and (t.combat_profile or curves[t.id]) end
function P.current()
	if not game.target_mode then return end
	local tg=game.target and game.target.target_type or {}
	local t=tg.talent or tg.talent_id or game.player.__talent_running
	return type(t)=="table" and t or t and game.player:getTalentFromId(t)
end
-- Inspecting a tile and hovering an action menu also use the targeting
-- overlay. Only a player action waiting for a target is a damage preview.
function P.aimed()
	if game.target_mode~="exclusive" or not game.player then return end
	return P.current()
end

-- Simulate only the guaranteed shield pools. No effects, callbacks, rolls or
-- hits are run. As in Actor:onTakeHit, each pool is spent once across hits.
local function forecastHit(hit,count,pools,pierce)
	local phase,time,normal=pools.displacement_shield or 0,pools.time_shield or 0,pools.damage_shield or 0
	local initial=phase+time+normal
	local total=hit.total*count
	if pierce==0 or normal==0 then
		local absorbed=math.min(initial,total)
		return total-absorbed,absorbed
	end
	-- Shield penetration is applied to each component in dispatch order.
	local keys={}
	for k in pairs(hit.parts) do keys[#keys+1]=k end
	table.sort(keys)
	local life=0
	for i=1,count do
		for _,k in ipairs(keys) do
			local value=hit.parts[k].amount
			local used=math.min(phase,value)
			value,phase=value-used,phase-used
			used=math.min(time,value)
			value,time=value-used,time-used
			if normal>0 then
				local adjusted=value*(1-pierce)
				if adjusted<=normal then
					value,normal=value-adjusted,normal-adjusted
				else
					value,normal=adjusted-normal,0
				end
			end
			life=life+value
		end
	end
	return life,initial-(phase+time+normal)
end
function P.forecast(p,target,pools)
	if not p or p.reason or not p.min or not p.max or not target or target.dead then return end
	local lo,hi=p.min,p.max
	if p.crit>=100 then lo,hi=p.critMin,p.critMax end
	if not lo or not hi or hi.total<=0 or S.active(target.invulnerable) then return end
	local source=p.ctx.source
	local pierce=math.max(0,math.min(100,source.damage_shield_penetrate or 0))/100
	local l1,s1=forecastHit(lo,p.count,pools,pierce)
	local l2,s2=forecastHit(hi,p.count,pools,pierce)
	local death=target.life-(target.die_at or 0)
	local life={low=math.min(l1,l2),high=math.max(l1,l2)}
	if death>0 and life.high>=death then
		life.kill=life.low>=death and L("Lethal","预计击杀") or L("May kill","可能击杀")
	end
	return {life=life,shield={low=math.min(s1,s2),high=math.max(s1,s2)}}
end
local function slot(a,key)
	local slot=a.inven and a.inven[a["INVEN_"..key]]
	return slot and slot[1]
end
function P.getSkillPreview(a,dst,t,hand,level)
	local profile=P.profile(t)
	if t and not profile then return {name=t.name,reason=L("No fixed hit","无固定击中伤害")} end
	local p={name=t and t.name or L("Basic attack","普通攻击"),count=profile and profile.count or 1}
	local off=hand=="offhand"
	local item=slot(a,off and "OFFHAND" or "MAINHAND")
	local ammo=slot(a,"QUIVER")
	local w=a:getObjectCombat(item,hand or "mainhand")
	local spell=profile and profile.kind~="weapon"
	local ranged=not spell and (profile and profile.ranged or item and item.archery)
	local lv=level or t and a:getTalentLevel(t) or 1
	local ctx={source=a,target=dst,talent=t,spell=spell,ranged=ranged,always=t and (t.archery_auto_hit or t.always_hit)}
	local lo,hi,crit,critMult,range,speed,origin
	if spell then
		local mind=profile.category=="Mind"
		hi=S.talent(lv,profile.low,profile.high)*(profile.factor or 1)
		lo=hi*(profile.min or 1)
		ctx.kind=profile.kind
		ctx.flat=a.added_spell_damage
		ctx.flatScale=t.damage_effectiveness or 1
		p.baseCrit=t.base_crit or S.spellCrit
		crit=(mind and a:combatMindCrit() or a:combatSpellCrit())+p.baseCrit-(a.__talent_running and a.__talent_running.base_crit or S.spellCrit)
		speed=mind and a:combatMindSpeed() or a:combatSpellSpeed()
		range=type(t.range)=="number" and t.range or nil
		p.ground=profile.ground
		if profile.bomb then
			local gem=a:hasAlchemistWeapon()
			if not gem or profile.bomb==2 and gem:getNumber()<2 then
				return {name=t.name,reason=profile.bomb==2 and L("Requires two alchemist gems","需要两枚炼金宝石") or L("Requires an alchemist gem","需要炼金宝石")}
			end
			local base,projection,_,more,kind=require("mod.class.combat.AlchemistBomb").parts(a,t,gem,lv)
			lo,hi,origin,ctx.kind,ctx.more=base,base,projection,kind,more
			range=a:getTalentRange(t)+(gem.alchemist_bomb and gem.alchemist_bomb.range or 0)
			p.bomb=true
		end
	else
		if off and item and item.special_combat then w=item.special_combat end
		if a.disarmed then w=nil ranged=false end
		if ranged and (not item or not item.archery or not ammo or ammo.archery_ammo~=item.archery or not ammo.combat) then
			p.reason=L("Requires matching ammunition","需匹配的弹药") return p
		end
		if off and not w then p.reason=L("No off-hand attack","无副手攻击") return p end
		w=w or a.combat or {}
		local b=ranged and ammo.combat or nil
		local base=b or w
		lo=a:combatDamage(w,nil,b)
		hi=lo*math.max(1,a:combatDamageRange(base))
		local mult=profile and profile.low+(profile.high-profile.low)*math.sqrt(lv/5) or 1
		if off and w.talented~="shield" then mult=mult*a:getOffHandMult(w) end
		if ranged then mult=mult*(w.dam_mult or 1) end
		ctx.weapon=w ctx.ammo=b ctx.melee=not ranged
		ctx.kind=not ranged and a.force_melee_damtype or base.damtype or "PHYSICAL"
		ctx.atk=ranged and a:combatAttackRanged(w,b) or a:combatAttack(w,nil,true)
		ctx.apr=a:combatAPR(base)+(ranged and w.apr or 0)
		ctx.effectiveness=mult ctx.flat=D.flats(a,w,b,ranged)
		speed=a:combatSpeed(w)
		p.baseCrit=base.physcrit or 1
		crit=a:combatCrit(base)-(dst and dst:combatCritReduction() or 0)+(dst and dst.combat_crit_vulnerable or 0)
		local setup=dst and dst:hasEffect(dst.EFF_SET_UP)
		local focus=dst and a:hasEffect(a.EFF_WARDEN_S_FOCUS)
		if setup and setup.src==a then crit=crit+setup.power end
		if focus and focus.target==dst then crit=crit+focus.power end
		critMult=((base.crit_power or 0)+(ranged and w.crit_power or 0))/100
		if focus and focus.target==dst then critMult=critMult+focus.power/100 end
		if dst and dst:hasEffect(dst.EFF_OFFGUARD) then critMult=critMult+.1 end
		range=t and type(t.range)=="number" and t.range or (ranged and (a.archery_range_override or w.range or 6) or 1)
	end
	p.category=spell and profile.category or ranged and "Ranged" or "Melee"
	origin=origin or profile and profile.origin or ctx.kind
	if not spell and not (profile and profile.origin) then
		origin=ranged and A.shotType(a,dst,t,ctx.kind) or A.basicType(a,t,ctx.kind)
	end
	if t and t.id=="T_DEATH_DANCE" and lv<3 then origin=ctx.kind end
	local def=A.types[origin]
	local options={telekinesis=a:hasEffect(a.EFF_TRANSCENDENT_TELEKINESIS),illumination=a:knowTalent(a.T_ILLUMINATION),do_wet=profile and profile.do_wet,daze=a.lightning_daze_tempest or 0}
	if p.bomb and origin=="LIGHTNING_DAZE" then options.daze=1 end
	p.ailments={}
	local function preview(id,cross,fallback)
		local e=A.definition(a,id)
		if e.hide or e.status=="beneficial" or e.subtype and e.subtype["cross tier"] then return end
		local r=A.preview{source=a,target=dst,effect=e,talent=t,cross=cross,fallback=fallback,
			school=origin=="WEAPON_STUN" and "physical" or nil}
		r.label=e.desc or id
		p.ailments[#p.ailments+1]=r
	end
	if def then
		ctx.kind=def.base
		if def.tier then
			local tier=A.definition(a,def.tier)
			local r=A.preview{source=a,target=dst,effect=tier,school=def.school,direct=def.tier}
			p.ailments[#p.ailments+1]=r
		end
		local factor=def.factor or 1
		if (origin=="ICE" or origin=="ICE_STORM" or origin=="GLACIAL_VAPOUR") and dst and dst:hasEffect(dst.EFF_WET) then factor=factor*1.3 end
		lo,hi=lo*factor,hi*factor
		for _,spec in ipairs(def) do
			if A.enabled(spec,dst,options) then preview(spec[1],spec[3],def.school) end
		end
	else
		local dt=require("engine.DamageType"):exists(origin)
		if dt and dt.ailments then
			local ids={}
			for id in pairs(dt.ailments) do ids[#ids+1]=id end
			table.sort(ids)
			for _,id in ipairs(ids) do
				local condition=origin=="THAUM" and ({STUNNED=a.T_CRYSTALLINE_FOCUS,FROZEN=a.T_UTTERCOLD,HURRICANE=a.T_HURRICANE})[id]
				if (not condition or a:isTalentActive(condition)) and id~="dynamic" and (a.tempeffect_def["EFF_"..id] or id=="knockback" or id=="pull") then
					preview(id,dt.ailments[id]=="cross",dt.ailment_school)
				end
			end
		end
	end
	p.conditional=profile and profile.conditional
	p.range=range
	p.distance=dst and core.fov.distance(a.x,a.y,dst.x,dst.y) or nil
	if dst and S.active(dst.invulnerable) then p.reason=L("Invulnerable","目标无敌")
	elseif range and dst and p.distance>range then p.reason=L("Out of range","超出攻击距离")
	elseif dst and game.level and game.level.map and not game.level.map.seens(dst.x,dst.y) then p.reason=L("Not visible","目标不可见") end
	ctx.atk=ctx.atk or a:combatAttack(nil,nil,true)
	p.chance,p.accuracy,p.evasion,p.factor=H.getHitChance(a,dst,ctx)
	p.accuracy=p.accuracy or S.rating(ctx.atk,a)
	p.crit=math.max(0,math.min(100,crit))
	p.critMult=S.crit(a)+(critMult or 0)+(a.combat_critical_power or 0)/100
	p.time=speed/math.max(.01,a.global_speed or 1)
	p.lo,p.hi=lo,hi
	p.ctx=ctx
	local function at(amount,mult)
		ctx.base={[ctx.kind]=amount}
		ctx.crit=mult
		return D.preview(ctx)
	end
	p.min=at(lo,1) p.max=at(hi,1)
	p.critMin=at(lo,p.critMult) p.critMax=at(hi,p.critMult)
	p.dots,p.dotMin={},{}
	local high,low=A.dotValues(p.max.raw,dst or {}),A.dotValues(p.min.raw,dst or {})
	for _,r in ipairs(p.ailments) do
		if def and high[r.effect] then p.dots[r.effect],p.dotMin[r.effect]=high[r.effect],low[r.effect] end
	end
	local avg=(p.min.total+p.max.total)/2
	local q=p.chance/100
	local frac=q*p.crit/100
	p.avg=avg
	p.expected=(avg*(1-frac)+(p.critMin.total+p.critMax.total)*.5*frac)*q*p.count
	ctx.crit=1
	return p
end
function P.list(a)
	local result={{name=L("Main hand","主手攻击"),hand="mainhand"}}
	if slot(a,"OFFHAND") then result[#result+1]={name=L("Off hand","副手攻击"),hand="offhand"} end
	local talents={}
	for id,lv in pairs(a.talents or {}) do
		local t=a:getTalentFromId(id)
		if lv>0 and t and P.profile(t) and not t.hide and id~="T_ATTACK" then talents[#talents+1]={name=t.name,t=t} end
	end
	table.sort(talents,function(x,y) return x.name<y.name end)
	for _,v in ipairs(talents) do result[#result+1]=v end
	return result
end
return P
