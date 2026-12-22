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
local TreeList = require "engine.ui.TreeList"
local Textbox = require "engine.ui.Textbox"
local Module = require "engine.Module"
local ActorTalents = require "engine.interface.ActorTalents"

module(..., package.seeall, class.inherit(engine.ui.Dialog))

function _M:init()
	self:generateList()

	engine.ui.Dialog.init(self, "Talents Finder", 1, 1)

	self.c_search = Textbox.new{title=_t"Search: ", text="", chars=100, max_len=9999, fct=function() end, on_change=function(text) self:search(text) end}

	self.c_tree = TreeList.new{width=game.w * 0.45, height=game.h * 0.8, scrollbar=true, columns={
		{width=20, display_prop="name"},
		{width=20, display_prop="addon"},
		{width=60, display_prop="tags_concat"},
	}, tree=self.tlist, fct=function(item, sel, v) self:use(item, sel, v) end}

	self:loadUI{
		{left=0, top=0, ui=self.c_search},
		{left=0, top=self.c_search, ui=self.c_tree},
	}
	self:setupUI(true, true)

	self.key:addBinds{ EXIT = function() game:unregisterDialog(self) end, }
end

function _M:search(text)
	local res = {}
	local searches = text:toTString():tokenize(" ")
	for i, t in ipairs(self.tlist) do
		-- local score = t.name:levenshtein_p(text) 
		-- local tscore = 0
		-- for _, tag in ipairs(t.tags) do tscore = tscore + tag:levenshtein_p(text) end
		-- score = score + tscore / #t.tags
		-- t.score = score
		t.score = 0
		for j, s in ipairs(searches) do
			if s ~= " " then t.score = t.score + (t.search:find(s) and 0 or 1) end
			-- if s ~= " " then t.score = t.score + t.search:levenshtein_p(s) end
		end
		res[#res+1] = t
	end
	table.sort(res, "score")
	for i, t in ipairs(res) do
		print(i, t.score, t.name, "::", t.search)
		if i >= 50 then break end
	end
end

function _M:generateList()
	local talents = {}
	for tid, t in pairs(ActorTalents.talents_def) do
		if not t.innate then
		-- if not t.innate and (tid == "T_FIREFLASH" or tid == "T_ARCANE_POWER" or tid == "T_RUSH") then
			local tags = {}
			local addon = nil
			local test = nil

			-- Find addon
			if t.action then test = t.action
			elseif t.activate then test = t.activate
			elseif t.info then test = t.info end
			if test then
				local e = debug.getinfo(test)
				if e and e.short_src then
					local _, _, a = e.short_src:find("^/data%-([^/]+)/")
					if a then addon = a end
				end
			end

			tags[t.mode] = true

			if t.generic then tags.generic = true end
			if t.no_silence then tags.nosilence = true end
			if t.is_spell then tags.spell = true end
			if t.is_mind then tags.mind = true end
			if t.is_nature then tags.nature = true end
			if t.is_antimagic then tags.antimagic = true end
			if t.is_unarmed then tags.unarmed = true end
			if t.is_necromancy then tags.necromancy = true end
			if t.is_race_evolution then tags.evolution = true end
			if t.is_class_evolution then tags.evolution = true end

			if type(t.tactical) == "table" then
				for kind, data in pairs(t.tactical) do
					if kind == "attackarea" then kind = "aoe" tags.attack = true end
					kind = kind:lower()
					tags[kind] = true
					if (kind == "attack" or kind == "aoe") and type(data) == "table" then
						for dt, _ in pairs(data) do if type(dt) == "string" then tags[dt:lower()] = true end end
					end
				end
			end

			tags = table.keys(tags)
			table.sort(tags)
			local tags_concat = table.concat(tags, ", ")

			local search = table.clone(tags)
			local tname = t.name:removeColorCodes():toTString():tokenize(" "):tokenize("'")
			for i, s in ripairs(tname) do if s == " " or s == "'" then else search[#search+1] = s end end
			table.sort(search)
			local search = table.concat(search, " "):lower()

			talents[#talents+1] = {
				id = tid, name = t.name:removeColorCodes(), addon = addon or "",
				tags = tags, tags_concat = tags_concat,
				color = {colors.simple((t.mode == "activated" and colors.LIGHT_GREEN) or (t.mode == "sustained" and colors.YELLOW) or colors.SLATE)},
				search = search,
			}
		end
	end
	table.sort(talents, "name")
	self.tlist = talents
end
