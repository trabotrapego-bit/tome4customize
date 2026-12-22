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

require "engine.class"
local Zone = require "engine.Zone"
local Dialog = require "engine.ui.Dialog"
local List = require "engine.ui.List"
local Module = require "engine.Module"
local ActorTalents = require "engine.interface.ActorTalents"

module(..., package.seeall, class.inherit(engine.ui.Dialog))

function _M:init(file)
	file = "/data-cults/general/npcs/blobs.lua"

	self:computeTalentsList()
	self:loadFile(file)

	engine.ui.Dialog.init(self, "NPC Designer", 1, 1)

	self:loadUI{

	}
	self:setupUI(true, true)

	self.key:addBinds{ EXIT = function() game:unregisterDialog(self) end, }
end

function _M:computeTalentsList()
	self.tlist = {}
	for tid, t in pairs(ActorTalents.talents_def) do
		local td = {t=t, tid=tid, tags={}}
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
		self.tlist[#self.tlist+1] = td
	end
end

function _M:loadFile(file)
	local res = {}
	local f, err = loadfile(file)
	local newenv newenv = {
		currentZone = Zone:getCurrentLoadingZone(),
		class = self,
		loaded = {},
		resolvers = resolvers,
		DamageType = require "engine.DamageType",
		entity_mod = nil,
		loading_list = res,
		ignoreLoaded = function(v) error("ignoreLoaded not supported") end,
		rarity = function(add, mult) error("rarity not supported") end,
		switchRarity = function(name) error("switchRarity not supported") end,
		newEntity = function(t)
			res[#res+1] = t
			return t
		end,
		importEntity = function(t)
			error("importEntity not supported")
		end,
		load = function(f, new_mod)
			error("load not supported")
		end,
		loadList = function(f, new_mod, list, loaded)
			error("loadList not supported")			
		end,
	}
	setfenv(f, setmetatable(newenv, {__index=_G}))
	f()
	setfenv(f, {})

	for i, def in ipairs(res) do
		print(i, "==", (def.name or "--").." ["..(def.define_as or "--").."]")
	end
end
