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

module(..., package.seeall, class.make)

function _M:listEditables(allow_game, addon_filter)
	local list = {}

	for sn, add in pairs(game.__mod_info.addons) do
		if not add.teaa and fs.getRealPath(add.dir) and (not addon_filter or addon_filter(add)) then
			table.insert(list, {short_name=add.short_name, addon=true, name=(add.dir:find("/dlcs/") and "[dlc] " or "[add] ")..add.long_name, path=fs.getRealPath(add.dir)})
		end
	end
	table.sort(list, "name")

	if allow_game and not game.__mod_info.team and fs.getRealPath(game.__mod_info.dir) then
		table.insert(list, 1, {short_name=game.__mod_info.short_name, game=true, name=game.__mod_info.name, path=fs.getRealPath(game.__mod_info.dir)})
	end
	return list
end

function _M:hasEditable(editables, short_name)
	for i, add in ipairs(editables) do
		if add.short_name == short_name then return add end
	end
end
