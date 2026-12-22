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

local data = {}

for _, add in ipairs(PathUtils:listEditables(true, function(add) return add.data and fs.getRealPath("/data-"..add.short_name.."/chats/") end)) do
	local list = {}
	local basepath = (add.game and "/data/" or "/data-"..add.short_name.."/").."zones/"
	for z in fs.iterate(basepath) do
		for f in fs.iterate(basepath..z.."/mapscripts/", "%.lua$") do
			list[#list+1] = {zone=z, file=f:gsub("%.lua$", "")}
		end
	end
	data[#data+1] = { name = add.name, short_name = add.short_name, list=list }
end

return json.encode(data)
