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

local DamageType = require "engine.DamageType"
local Zone = require "engine.Zone"
local ActorTalents = require "engine.interface.ActorTalents"

-- Hack DamageType to be able to detect them as such instead of just a string
DamageType = table.clone(DamageType, false)
for type, def in pairs(DamageType.dam_def) do
	DamageType[type] = {__damage_type=type}
end

function loadFile(file)
	local ok = true
	local res = {}
	local f, err = loadfile(file)
	local newenv newenv = {
		currentZone = Zone:getCurrentLoadingZone(),
		class = {},
		loaded = {},
		resolvers = resolvers,
		DamageType = DamageType,
		entity_mod = nil,
		loading_list = res,
		ignoreLoaded = function(v) ok = false print("ignoreLoaded not supported") end,
		rarity = function(add, mult) ok = false print("rarity not supported") end,
		switchRarity = function(name) ok = false print("switchRarity not supported") end,
		newEntity = function(t)
			res[#res+1] = t
			return t
		end,
		importEntity = function(t)
			ok = false print("importEntity not supported")
		end,
		load = function(f, new_mod)
			ok = false print("load not supported")
		end,
		loadList = function(f, new_mod, list, loaded)
			ok = false print("loadList not supported")			
		end,
	}
	setfenv(f, setmetatable(newenv, {__index=_G}))
	f()
	setfenv(f, {})

	local fct_codes = {}
	local filelines = fs.readAll(file):gsub('\r', ''):split('\n')
	local function extractCode(fct)
		local dinfo = debug.getinfo(fct)
		if not dinfo.linedefined or not dinfo.lastlinedefined then ok = false print("function can not be debugged") return end
		local code = {}
		if dinfo.linedefined < dinfo.lastlinedefined then
			code[#code+1] = filelines[dinfo.linedefined]:gsub("^.*function%(", "function(")
			local mintabs = 9999
			for i = dinfo.linedefined + 1, dinfo.lastlinedefined - 1 do
				-- For non empty lines, compute min tabs so we can correctly re-indent
				if filelines[i] ~= "" or not filelines[i]:find("^%s*$") then
					local _, _, tabs = filelines[i]:find("^(\t*)")
					if tabs then mintabs = math.min(mintabs, #tabs) else mintabs = 0 end
				end
				code[#code+1] = filelines[i]
			end
			code[#code+1] = filelines[dinfo.lastlinedefined]:gsub("%send[%s,].*$", "end")

			-- Reindent
			if mintabs > 0 then
				for i = 2, #code - 1 do
					code[i] = "\t"..code[i]:sub(mintabs+1)
				end
			end
		else
			code[#code+1] = filelines[dinfo.linedefined]:gsub("^.*function%((.*)end[%s,]", "function(%1end")
		end
		fct_codes[fct] = table.concat(code, '\n')
	end
	if not ok then return nil end

	local function findFunctions(o)
		for k, e in pairs(o) do
			if type(k) == "function" then extractCode(k) end
			if type(e) == "function" then extractCode(e) end
			if type(k) == "table" then findFunctions(k) end
			if type(e) == "table" then findFunctions(e) end
		end
	end
	local function replaceFunctionsWithCode(o)
		local k, e = next(o)
		while k do
			local nk, ne = next(o, k)
			if type(k) == "table" then replaceFunctionsWithCode(k) end
			if type(e) == "table" then replaceFunctionsWithCode(e) end

			local ak, ae = k, e
			if type(k) == "function" then ak = {__inline_fct=fct_codes[k]} end
			if type(e) == "function" then ae = {__inline_fct=fct_codes[e]} end
			if ak ~= k or ae ~=e then o[ak] = ae end
			k, e = nk, ne
		end
	end

	for i, def in ipairs(res) do
		-- print(i, "==", (def.name or "--").." ["..(def.define_as or "--").."]")
		findFunctions(def)
		replaceFunctionsWithCode(def)
	end
	-- print(table.serialize(res))

	return res, fct_codes
end
-- local res, fct_codes = loadFile("/data-cults/general/objects/world-artifacts.lua")
-- local res, fct_codes = loadFile("/data-cults/general/npcs/horror-special-test.lua")
local res, fct_codes = loadFile("/data-cults/general/npcs/blobs.lua")
-- local res, fct_codes = loadFile("/data/general/npcs/horror.lua")
-- local res, fct_codes = loadFile("/data/general/npcs/orc-vor.lua")
-- table.print(res)

engine.DamageType = OldDamageType

return table.serialize(res)
