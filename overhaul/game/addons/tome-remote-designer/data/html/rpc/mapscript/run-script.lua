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

local req = ({...})[1]
local json = require "mod.class.remotedesigner.json"
local PathUtils = require "mod.class.remotedesigner.PathUtils"
local Zone = require "mod.class.Zone"
local Level = require "engine.Level"
local Map = require "engine.Map"
local Tilemap = require "engine.tilemaps.Tilemap"
local MapScript = require "engine.generator.map.MapScript"
local order = json.decode(mime.unb64(req.parsed_url.query))



local zone = Zone.new(order.zone)
local map = Map.new(zone.width, zone.height)
local level = Level.new(order.level, map)
local ms = MapScript.new(zone, map, level, {})

local tmlist = {}
local oldinit = Tilemap.init
Tilemap.init = function(self, ...)
	if self:getClassName() ~= "engine.tilemaps.Proxy" then
		local i = 1
		local line = nil
		while debug.getinfo(i) do
			local d = debug.getinfo(i)
			if d.name == "loadString" then line = d.currentline break end
			i = i + 1
		end

		if line then tmlist[#tmlist+1] = {line=line, tm=self} print("--!!--", self:getClassName(), line) end
	end
	return oldinit(self, ...)
end

rng.seed(order.seed)
local tm = ms:loadString(order.data)
Tilemap.init = oldinit

local res = {}

res.final = table.concat(tm:getResult(), "\n")
res.tms = {}

for i, ttm in ipairs(tmlist) do
	if true then
		res.tms["line"..ttm.line] = {
			class = ttm.tm:getClassName(),
			data = table.concat(ttm.tm:getResult(), "\n"),
		}
	end
end

return res
