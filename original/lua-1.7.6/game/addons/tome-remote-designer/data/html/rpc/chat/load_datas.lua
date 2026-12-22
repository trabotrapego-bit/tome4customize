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

local json = require "mod.class.remotedesigner.json"
local PathUtils = require "mod.class.remotedesigner.PathUtils"
local Faction = require "engine.Faction"
local ActorInventory = require "engine.interface.ActorInventory"
local Birther = require "mod.dialogs.Birther"

local data = {quests={}, zones={}, factions={}, inven_slots={}, descriptors={}}

------------------------------------------------------------------------
-- Quests
------------------------------------------------------------------------
for _, add in ipairs(PathUtils:listEditables(true, function(add) return add.data and fs.getRealPath("/data-"..add.short_name.."/quests/") end)) do
	local basepath = (add.game and "/data/" or "/data-"..add.short_name.."/").."quests/"
	for f in fs.iterate(basepath, function(f) return f:find("%.lua$") end) do
		data.quests[#data.quests+1] = (add.game and "" or (add.short_name.."+"))..f:gsub("%.lua$", "")
	end
end

------------------------------------------------------------------------
-- Zones
------------------------------------------------------------------------
for _, add in ipairs(PathUtils:listEditables(true, function(add) return add.data and fs.getRealPath("/data-"..add.short_name.."/zones/") end)) do
	local basepath = (add.game and "/data/" or "/data-"..add.short_name.."/").."zones/"
	for f in fs.iterate(basepath, function(f) return not f:find("%.") end) do
		data.zones[#data.zones+1] = (add.game and "" or (add.short_name.."+"))..f
	end
end

------------------------------------------------------------------------
-- Factions
------------------------------------------------------------------------
for name, _ in pairs(Faction.factions) do
	data.factions[#data.factions+1] = name
end
table.sort(data.factions)

------------------------------------------------------------------------
-- Inventory slots
------------------------------------------------------------------------
for _, d in ipairs(ActorInventory.inven_def) do
	data.inven_slots[#data.inven_slots+1] = d.short_name
end

------------------------------------------------------------------------
-- Birth descriptors
------------------------------------------------------------------------
for i, b in ipairs(Birther.birth_descriptor_def) do
	-- data.descriptors[b.type] = data.descriptors[b.type] or {}
	-- table.insert(data.descriptors[b.type], b.name)
	data.descriptors[#data.descriptors+1] = {type=b.type, name=b.name}
end
table.sort(data.descriptors, function(a, b) if a.type == b.type then return a.name < b.name else return a.type < b.type end end)

return json.encode(data)
