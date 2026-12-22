-- ToME4 Overhaul. GPL-3.0-or-later.
local S=require "mod.class.combat.CombatScaling"
local A=require "mod.class.combat.AilmentSystem"
local H=require "mod.class.combat.HitCalculator"
local D=require "mod.class.combat.DamageCalculator"
local L=S.label
local Stats={}
local names={ignite="点燃",bleed="流血",poison="中毒",shock="感电",daze="眩晕",pull="拉扯",stun="震慑",freeze="冻结",electrocute="触电",pin="定身",knockback="击退",silence="沉默",confusion="混乱",disarm="缴械",sleep="睡眠",blind="致盲",fear="恐惧",stone="石化",slow="减速"}
function Stats.controlName(k,a)
	if names[k] then return L(k,names[k]) end
	return A.definition(a or game.player,k).desc or k
end
function Stats.school(group)
	return L(({magical="Spell",physical="Physical",mental="Mental"})[group] or "Other",
		({magical="法术",physical="物理",mental="精神"})[group] or "其他")
end
function Stats.cross(r)
	local e=r.cross and A.definition(game.player,r.cross)
	return e and (e.desc or r.cross) or "-"
end
function Stats.formula()
	return L("Equal power and save give a 50% application rate. Each point of difference changes it by 2.5 percentage points, from 0% to 100%. At a 40% rate, each hit adds 40% progress with a 40% chance to add another 100%. Immunity reduces the total. At 100% the effect triggers and progress resets.\nEligible effects use this hit alone after immunity. Each full 50 percentage points above 100% adds 1 cross-tier turn. A hit of 150% grants 1 turn and 200% grants 2 turns.",
		"强度等于豁免时，附着率为 50%。每相差 1 点，附着率增减 2.5 个百分点，最低 0%，最高 100%。以 40% 为例，每次命中累积 40%，另有 40% 几率多累积 100%。免疫按比例削减本次总量。累积满 100% 触发并清零。\n允许跨阶时，只看扣除免疫后的单次附着量。超过 100% 的部分每满 50 个百分点，附加 1 回合跨阶效果。150% 为 1 回合，200% 为 2 回合。")
end
Stats.percent=S.ailmentPercent
function Stats.buildup(r)
	if r.blocked then return L("Blocked","无法累积") end
	if r.low==r.high then return Stats.percent(r.low) end
	return Stats.percent(r.low)..L(" or "," 或 ")..Stats.percent(r.high)
end
function Stats.tierText(r)
	if r.turns==0 then return L("No cross-tier","无法跨阶") end
	return Stats.percent(r.tierChance).." · "..r.turns..L(r.turns==1 and " turn" or " turns"," 回合")
end
function Stats.damageName(k)
	local dt=require("engine.DamageType"):get(k)
	return dt and (dt.text_color or "#WHITE#")..dt.name.."#LAST#" or k
end
function Stats.range(lo,hi)
	if math.abs(hi-lo)<.05 then return ("%.1f"):format(lo) end
	return ("%.1f - %.1f"):format(lo,hi)
end
-- Observing a unit must not give the viewer a fresh stealth detection roll.
function Stats.visible(a,viewer)
	if not a or not viewer then return false end
	if a==viewer then return true end
	if not a.x or not a.y or not game.level or not game.level.map.seens(a.x,a.y) then return false end
	if a.invisible or a.stealth then
		local cached=viewer.can_see_cache and viewer.can_see_cache[a]
		return cached and cached["nil/nil"] and cached["nil/nil"][1] or false
	end
	return viewer:canSee(a)
end
-- Keep the identity with the label when sorting. Different effects may have
-- the same translated name, but their descriptions use different parameters.
local function byLabel(x,y)
	if x.label==y.label then return x.id<y.id end
	return x.label<y.label
end
function Stats.getSnapshot(a)
	local s={armour=S.armourValue(a:combatArmor(),0,a:combatArmorHardiness()),
		evasion=S.evasion(a:combatDefense(),a),ranged=S.evasion(a:combatDefenseRanged(),a),
		accuracy=S.rating(a:combatAttack(nil,nil,true),a),shield=0,capacity=0,shields={},pools={},
		controls={},resists={},effects={},resources={},sustains={}}
	for _,v in ipairs({"damage_shield","time_shield","displacement_shield"}) do
		local pool=v=="displacement_shield" and v or v.."_absorb"
		if S.active(a[v]) and a[pool] and (v~="displacement_shield" or (a.displacement_shield_chance or 0)>=100) then
			local val=math.max(0,a[pool])
			local mx=a[pool.."_max"] or val
			s.pools[v]=val
			s.shield=s.shield+val s.capacity=s.capacity+mx
			s.shields[#s.shields+1]=("%s  %.0f / %.0f"):format(L(v,({damage_shield="伤害护盾",time_shield="时空护盾",displacement_shield="偏移护盾"})[v]),val,mx)
		end
	end
	for _,k in ipairs(S.types) do
		local res,cap,raw=D.resistance(a,k)
		s.resists[#s.resists+1]={key=k,value=a:combatGetResist(k),cap=cap,over=math.max(0,raw-cap)}
	end
	s.powers={physical=a:combatPhysicalpower(),magical=a:combatSpellpower(),mental=a:combatMindpower()}
	s.saves={physical=a:combatPhysicalResist(),magical=a:combatSpellResist(),mental=a:combatMentalResist()}
	local keys,seen={},{}
	for _,k in ipairs(A.order) do keys[#keys+1]=k seen[k]=true end
	local extra={}
	for k,entry in pairs(a.oh_control or {}) do
		if not seen[k] and entry.value>0 and not A.definition(a,k).hide then extra[#extra+1]=k end
	end
	table.sort(extra)
	for _,k in ipairs(extra) do keys[#keys+1]=k end
	s.byKey={}
	for _,k in ipairs(keys) do
		local entry=a.oh_control and a.oh_control[k]
		local n=entry and entry.value or 0
		local max=A.getThreshold(a,k)
		s.controls[#s.controls+1]={name=Stats.controlName(k,a),key=k,value=n,max=max,ratio=n/max,immune=A.immunity(a,k),protect=A.hard[k] and (a.oh_protect or 0) or 0}
		s.byKey[k]=s.controls[#s.controls]
	end
	for id,p in pairs(a.tmp or {}) do
		local e=a.tempeffect_def[id]
		if e and not e.hide then
			local bad=e.status=="detrimental"
			local extra=(p.oh_snapshot or p.oh_instances) and (" %.1f%s"):format(p.power,L("/turn","/回合")) or ""
			local name=(e.display_desc and e.display_desc(a,p) or e.desc)..extra
			-- Like both HUDs, count the active turn before the next expiry check.
			local turns=e.decrease>0 and math.max(0,p.dur+1) or nil
			local label=(bad and "#LIGHT_RED#" or "#LIGHT_GREEN#")..name..(turns and (" (%d)"):format(turns) or "").."#LAST#"
			s.effects[#s.effects+1]={id=id,label=label,name=name,turns=turns,status=e.status or "neutral"}
		end
	end
	table.sort(s.effects,byLabel)
	for id,v in pairs(a.sustain_talents or {}) do
		local t=v and a:getTalentFromId(id)
		if t and not t.hide then s.sustains[#s.sustains+1]={id=id,label=t.name} end
	end
	table.sort(s.sustains,byLabel)
	for _,r in ipairs(a.resources_def or {}) do
		if not r.hidden_resource and a:knowTalent(r.talent) then
			local cur=a[r.getFunction](a)
			local mx=a[r.getMaxFunction](a)
			s.resources[#s.resources+1]=("%s%s#LAST#  %.1f%s  (%+.1f)"):format(r.color or "#WHITE#",r.name,cur or 0,mx and (" / %.0f"):format(mx) or "",a[r.regen_prop] or 0)
		end
	end
	return s
end
return Stats
