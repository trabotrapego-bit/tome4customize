-- ToME - Tales of Maj'Eyal
-- Copyright (C) 2009 - 2019 Nicolas Casalini
--
-- This program is free software: you can redistribute it and/or modify
-- it under the terms of the GNU General Public License as published by
-- the Free Software Foundation, either version 3 of the License, or
-- (at your option) any later version.
--
-- This program is distributed in the hope that it will be useful,
-- but WITHOUT ANY WARRANTY; without even the implied warranty of
-- MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
-- GNU General Public License for more details.
--
-- You should have received a copy of the GNU General Public License
-- along with this program.  If not, see <http://www.gnu.org/licenses/>.
--
-- Nicolas Casalini "DarkGod"
-- darkgod@te4.org

-------------------------------------------------------------------------------
-- Export all kind of game data for use in the editor: factions, talents, ...
-------------------------------------------------------------------------------

local DamageType = require "engine.DamageType"
local Faction = require "engine.Faction"
local Autolevel = require "engine.Autolevel"
local Actor = require "mod.class.Actor"
local ActorTalents = require "engine.interface.ActorTalents"

local data = {}

-------------------------------------------------------------------------------
-- DamageType
-------------------------------------------------------------------------------
data.damage_types = {}
for type, f in pairs(DamageType.dam_def) do
	data.damage_types[#data.damage_types+1] = {name=f.name, type=f.type}
end
table.sort(data.damage_types, "name")

-------------------------------------------------------------------------------
-- Factions
-------------------------------------------------------------------------------
data.factions = {}
for short_name, f in pairs(Faction.factions) do
	data.factions[#data.factions+1] = {name=f.name, short_name=short_name}
end
table.sort(data.factions, "name")

-------------------------------------------------------------------------------
-- Actor ranks
-------------------------------------------------------------------------------
data.actor_ranks = {}
for _, rank in ipairs(Actor:allowedRanks()) do
	local fake = Actor.new{rank = rank}
	local rname, rcolor = fake:TextRank()
	data.actor_ranks[#data.actor_ranks+1] = {rank=rank, name=rname:capitalize()}
end

-------------------------------------------------------------------------------
-- Actor Sizes
-------------------------------------------------------------------------------
data.actor_sizes = {}
for size = 1, 20 do
	local fake = Actor.new{size_category = size}
	local sname = fake:TextSizeCategory()
	if size > 6 then sname = sname.." ("..(size - 5)..")" end
	data.actor_sizes[#data.actor_sizes+1] = {size=size, name=sname:capitalize()}
end

-------------------------------------------------------------------------------
-- Autolevel schemes
-------------------------------------------------------------------------------
data.autolevel_schemes = {}
for name, def in pairs(Autolevel.schemes) do
	data.autolevel_schemes[#data.autolevel_schemes+1] = {name=name}
end

-------------------------------------------------------------------------------
-- Talents, with tags
-------------------------------------------------------------------------------
data.talents = {}
for tid, t in pairs(ActorTalents.talents_def) do
	local td = {tags={}}
	td.tid = tid
	td.name = t.name
	td.short_name = td.short_name
	td.image = t.image
	td.tags[t.type[1]] = true
	td.tags["position"..t.type[2]] = true
	td.tags[t.name:lower()] = true
	td.tags[t.mode] = true
	if t.generic then td.tags.generic = true end
	if t.no_silence then td.tags.nosilence = true end
	if t.is_spell then td.tags.spell = true end
	if t.is_mind then td.tags.mind = true end
	if t.is_nature then td.tags.nature = true end
	if t.is_antimagic then td.tags.antimagic = true end
	if t.is_unarmed then td.tags.unarmed = true end
	if t.is_steam then td.tags.steam = true end
	if t.no_energy == true then td.tags.noenergy = true end
	data.talents[t.id] = td
end
-- table.print(data.talents)

return data
