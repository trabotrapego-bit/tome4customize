-- ToME4 Overhaul. GPL-3.0-or-later.
-- Conversion between the 1.7.6 item scale and the new combat model.
local S = {
	version = "poe2-v2", armour = 12, hardness = 30, weapon = 1.3234, midWeaponBonus = .09, naturalWeapon = 1.04, monsterAccuracy = .55, monsterLevel = .18, spellCrit = 5,
	resistCap = 75, maxResist = 90, entropyReset = 4, protection = 2,
	ailmentThreshold = 100, ailmentDifferenceScale = 20, crossTierStep = 50,
	ailmentDecay = 10, ailmentDecayDelay = 3,
	types = {"PHYSICAL","FIRE","COLD","LIGHTNING","ACID","NATURE","BLIGHT",
		"LIGHT","DARKNESS","ARCANE","TEMPORAL","MIND"},
}
S.simple = {}
for _,k in ipairs(S.types) do S.simple[k] = true end

-- Temporary counters remain at zero after removal. Match Entity:attr for
-- flags, including plain tables used by previews and formula tests.
function S.active(value)
	return value ~= nil and value ~= false and value ~= 0
end

-- Keep near misses distinct from a full meter or a cross-tier threshold.
function S.ailmentPercent(v)
	if v>0 and v<.01 then return "<0.01%" end
	for threshold=S.ailmentThreshold,S.ailmentThreshold*2,S.crossTierStep do
		if v<threshold-1e-9 and v>threshold-.01 then return "<"..threshold.."%" end
	end
	return (("%.2f"):format(v):gsub("0+$",""):gsub("%.$","")).."%"
end

function S.playerSide(a)
	return a and (a.player or type(a.summoner) == "table" and a.summoner.player)
end

function S.crit(a)
	return a.player and 2 or S.playerSide(a) and 1.7 or 1.3
end

function S.weaponBase(a, w, ammo)
	local item = ammo or w or {}
	local raw = item.dam or 1
	if a.knowTalent and a.T_FORM_AND_FUNCTION and a:knowTalent(a.T_FORM_AND_FUNCTION) then
		raw = raw + a:callTalent(a.T_FORM_AND_FUNCTION, "getDamBoost", item)
	end
	-- Unarmed NPCs frequently have a fixed dam of 1 and no generated item.
	if item == a.combat and not ammo then
		raw = math.max(raw, (a.player and 6 or 4) + (a.level or 1)*.65)
	end
	-- Piecewise fit for steel and dwarven steel. Endpoints at 14 and 60
	-- remain unchanged. The item curve stays strictly increasing.
	local scale = S.weapon
	if item == a.combat and not ammo and not S.playerSide(a) then
		scale = S.naturalWeapon
	elseif item ~= a.combat then
		local weight = math.max(0,math.min((raw-14)/10,(60-raw)/36))
		scale = scale*(1 + S.midWeaponBonus*weight)
	end
	return math.max(0, raw) * scale * (1 + (a.combatTrainingPercentInc and a:combatTrainingPercentInc(w or item) or 0))
end

-- The reference power is a property of the *effective talent level* only.
-- Keep the original low/high parameters and rescaleDamage exponent.
function S.reference(level)
	local l = math.max(0, level or 1)
	return l <= 1.3 and 20 + 10*l/1.3 or l <= 3.9 and 30 + (l-1.3)*11 or 58.6 + (l-3.9)*8
end
function S.talentAtReference(level, base, high, ref)
	local l = math.max(0, level)
	local ratio = (.2+.8*math.sqrt(l))/(.2+.8*math.sqrt(5))
	return math.max(0, high * (base+ref) / (base+100) * ratio)^1.04
end
function S.talent(level, base, high)
	return S.talentAtReference(level, base, high, S.reference(level))
end

-- Base staff powers 10..30 give 15..35% MORE. Keep the bonuses of
-- potent staves and the explicit staff_power of fixed artifacts.
function S.staffMore(power)
	return math.floor(power+.5)+5
end

function S.rating(accuracy, a)
	local lv=a.level or 1
	local bonus=S.playerSide(a) and lv*.45 or math.min(10,lv)*.45+math.max(lv-10,0)*S.monsterLevel
	return math.max(1, (accuracy or 0) + 5 + bonus) * 4 * (S.playerSide(a) and 1 or S.monsterAccuracy)
end
function S.evasion(defence, a)
	if a.no_evasion then return 0 end
	return math.max(0, (defence or 0) + 5 + (a.level or 1)*.45) * 8
end
function S.armourValue(armour, apr, hardness)
	return math.max(0, armour - (apr or 0))*S.armour*math.max(0, hardness or S.hardness)/S.hardness
end
function S.tracing()
	return config and config.settings and config.settings.tome and config.settings.tome.combat_trace
end
function S.trace(...)
	if S.tracing() then
		print("[OVERHAUL]", ...)
	end
end
-- Resolve the temporary value handles owned by items, talents and effects.
-- Only used by the opt-in log. Never query a talent action or generate a description.
local fields={inc_damage=true,staff_attunement_more=true,spells_bonus_level=true,damage_more=true,more_by_type=true,damage_conversion=true,damage_gain=true,added_damage=true,
	added_spell_damage=true,melee_project=true,ranged_project=true,combat_critical_power=true,resists_pen=true,
	combat_physcrit=true,combat_spellcrit=true,combat_mindcrit=true,resists=true,damage_taken_as=true,shock_taken=true,
	flat_damage_armor=true,increased_taken=true,combat_armor=true,combat_def=true,combat_atk=true,combat_apr=true}
local function dump(uid,owner,key,v,depth)
	if type(v)=="table" and depth<3 then
		for k,n in pairs(v) do dump(uid,owner,key.."."..tostring(k),n,depth+1) end
	elseif type(v)=="number" then S.trace("source",uid,owner,key,v) end
end
function S.sources(a)
	if not a or not a.compute_vals then return end
	local function show(owner,k,id)
		if fields[k] then dump(a.uid,owner,k,a.compute_vals[id],0) end
	end
	for _,inv in pairs(a.inven or {}) do
		if type(inv)=="table" then
			for _,o in ipairs(inv) do
				if type(o.wielded)=="table" then for k,id in pairs(o.wielded) do show(o.name,k,id) end end
			end
		end
	end
	for _,list in ipairs({a.talents_learn_vals or {},a.sustain_talents or {},a.tmp or {}}) do
		for owner,p in pairs(list) do
			if type(p)=="table" then
				for _,pair in ipairs(p.__tmpvals or {}) do show(owner,pair[1],pair[2]) end
			end
		end
	end
end
function S.label(en,zh)
	local locale=config and config.settings and config.settings.locale
	return (locale=="zh_hans" or locale=="zh_hant") and zh or en
end
return S
