-- ToME4 Overhaul. GPL-3.0-or-later.
-- Only the main explosion carries these multipliers. The gem's separate splash
-- is its own projection. Do not put a temporary modifier on the actor.
local S=require "mod.class.combat.CombatScaling"
local D=require "mod.class.combat.DamageCalculator"
local L=S.label
local B={}

-- The 1.7.6 gem curve. Only the material tier is read from the item.
local gemReference={20,35,50,65,70}
function B.tier(ammo)
	return math.max(1,math.min(#gemReference,math.floor(tonumber(ammo and ammo.material_level) or 1)))
end

-- Match vanilla at the same power curve, with S.reference in place of actor
-- spellpower. Tier 1 supplies the base. Only the ratio to tier 1 is MORE.
function B.curve(level,p,ammo)
	local ref=S.reference(level)
	local base=S.talentAtReference(level,p.low,p.high,(ref+gemReference[1])/2)
	local tier=B.tier(ammo)
	if tier==1 then return base,0 end
	local full=S.talentAtReference(level,p.low,p.high,(ref+gemReference[tier])/2)
	return base,100*(full/base-1)
end

-- Return a fresh list for this cast. Explosion Expert can append a third entry.
function B.parts(actor,t,ammo,level)
	local p=t.combat_profile
	local base,tierMore=B.curve(level or actor:getTalentLevel(t),p,ammo)
	local more={tierMore,ammo.alchemist_bomb and ammo.alchemist_bomb.power or 0}
	local origin,kind,particle="PHYSICAL","PHYSICAL","ball_physical"
	if p.bomb==2 then origin="SPELLKNOCKBACK"
	elseif actor:isTalentActive(actor.T_ACID_INFUSION) then origin,kind,particle="ACID_BLIND","ACID","ball_acid"
	elseif actor:isTalentActive(actor.T_LIGHTNING_INFUSION) then origin,kind,particle="LIGHTNING_DAZE","LIGHTNING","ball_lightning_beam"
	elseif actor:isTalentActive(actor.T_FROST_INFUSION) then origin,kind,particle="ICE","COLD","ball_ice"
	elseif actor:isTalentActive(actor.T_FIRE_INFUSION) then origin,kind,particle="FIREBURN","FIRE","fireflash" end
	return base,origin,particle,more,kind
end

-- Preserve the public pre-crit damage getter used by talent queries.
function B.computeDamage(actor,t,ammo)
	local base,origin,particle,more=B.parts(actor,t,ammo)
	return base*D.more{more=more},origin,particle
end

function B.info(actor,t)
	local two=t.combat_profile.bomb==2
	local desc=two and L("Consume two alchemist gems to cause a physical explosion and knockback.",
		"消耗两枚炼金宝石，造成物理爆炸并击退目标。")
		or L("Throw one alchemist gem. Infusions change the damage type.",
		"投掷一枚炼金宝石，灌注可以改变爆炸伤害类型。")
	local ammo=actor:hasAlchemistWeapon()
	if ammo then
		local base,origin,_,more,kind=B.parts(actor,t,ammo)
		local rule=require("mod.class.combat.AilmentSystem").types[origin]
		local hit=D.preview{source=actor,talent=t,base={[kind]=base*(rule and rule.factor or 1)},
			flat=actor.added_spell_damage,flatScale=t.damage_effectiveness or 1,more=more}.total
		desc=desc..L("\nMain hit %.1f %s before defences. Tier vs tier 1 %+.2f%% MORE, gem effect %+d%% MORE.",
			"\n主爆炸减伤前非暴击伤害 %.1f（%s）。相对一阶 %+.2f%% MORE，宝石特效 %+d%% MORE。"):format(
			hit,require("engine.DamageType"):get(kind).name,more[1],more[2])
	else
		desc=desc..L("\nEquip alchemist gems to see damage.","\n装备炼金宝石后显示伤害。")
	end
	return desc..L("\nThe tier multiplier depends on effective talent level. Separate gem effects still apply.",
		"\n阶级倍率随技能有效等级变化。保留宝石特效，额外溅射单独结算。")
end
return B
