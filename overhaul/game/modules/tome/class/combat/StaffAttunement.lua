-- ToME4 Overhaul. GPL-3.0-or-later.
-- The first entry is the default focus for single-type utility effects.
-- All entries are equal candidates for Channel Staff and receive full MORE.
local L=require("mod.class.combat.CombatScaling").label
local T={}
T.order={"magestaff","arcanestaff","necrostaff","vilestaff","chronostaff","starstaff","alchemystaff"}
T.groups={
	magestaff={"FIRE","COLD","LIGHTNING","ARCANE"},
	arcanestaff={"ARCANE","PHYSICAL","LIGHTNING","FIRE"},
	necrostaff={"DARKNESS","COLD","BLIGHT","PHYSICAL"},
	vilestaff={"BLIGHT","ACID","PHYSICAL","FIRE","DARKNESS"},
	chronostaff={"TEMPORAL","PHYSICAL","ARCANE"},
	starstaff={"LIGHT","DARKNESS","PHYSICAL","FIRE"},
	alchemystaff={"PHYSICAL","ACID","FIRE","COLD","LIGHTNING"},
}
-- Authored artifact restrictions and the pre-theme save format use these sets.
T.classic={
	magestaff=T.groups.magestaff,
	starstaff={"LIGHT","DARKNESS","TEMPORAL","PHYSICAL"},
	vilestaff={"DARKNESS","BLIGHT","ACID","FIRE"},
}
local names={
	magestaff={"Elements","元素"},arcanestaff={"Arcane","奥术"},
	necrostaff={"Necromancy","死灵"},vilestaff={"Corruption","堕落"},
	chronostaff={"Chronomancy","时空"},starstaff={"Celestial","星月"},
	alchemystaff={"Alchemy","炼金"},harmonystaff={"Harmony","和谐"},
	powerstaff={"Power","威能"},exoticstaff={"Exotic","异界"},
}
function T.name(id)
	local pair=names[id]
	return pair and L(pair[1],pair[2]) or id
end
function T.contains(group,kind)
	for _,k in ipairs(group or {}) do if k==kind then return true end end
	return false
end
function T.list(staff)
	if staff:getStaffFlavorList()==T.groups then return T.order end
	local list=table.keys(staff:getStaffFlavorList())
	table.sort(list)
	return list
end
function T.canAttune(staff)
	local learned=staff.wielder and staff.wielder.learn_talent
	return not staff.no_command and learned and learned.T_COMMAND_STAFF
end
function T.types(staff)
	-- Fixed, non-commandable staves still shoot their own damage type.
	local c=staff.combat
	if T.canAttune(staff) then
		local group=staff:getStaffFlavor(staff.flavor_name)
		if group and #group>0 then return group end
	end
	return {c.element or c.damtype or "ARCANE"}
end
function T.describe(kinds)
	local result={}
	for _,kind in ipairs(kinds) do
		result[#result+1]=require("engine.DamageType"):get(kind).name
	end
	return table.concat(result,L(", ","、"))
end
function T.usesFocus(staff)
	if staff.combat.melee_element or staff.use_power then return true end
	if not staff.combat.is_greater then
		for key,value in pairs(staff.command_staff or {}) do
			if value and key~="staff_attunement_more" then return true end
		end
	end
	return false
end
return T
