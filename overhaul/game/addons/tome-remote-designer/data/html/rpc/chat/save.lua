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

local editables = PathUtils:listEditables(true, function(add) return add.data and fs.getRealPath("/data-"..add.short_name.."/chats/") end)

local order = json.decode(mime.unb64(req.parsed_url.query))
if order.data and order.file and order.short_name and PathUtils:hasEditable(editables, order.short_name) then
	local add = PathUtils:hasEditable(editables, order.short_name)
	print("[ChatEditor] saving chat", order.file, order.short_name, add.path)
	local wdir = fs.getWritePath()
	fs.setWritePath(add.path)
	local f = fs.open("/data/chats/"..order.file..".chat", "w")
	f:write(order.data)
	f:close()
	fs.setWritePath(wdir)
end

return true
