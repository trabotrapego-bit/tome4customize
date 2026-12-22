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

local copas = require "copas"
local http = require "socket.http"
local hfile = require "xavante.filehandler"
local luafile = require "xavante.luahandler"
local xavante = require "xavante"

module(..., package.seeall, class.make)

function _M:init()
	self.running = false
end

function _M:start()
	if not self.inited then
		-- Define here where Xavante HTTP documents scripts are located
		local webDir = "/data-remote-designer/html/"

		local simplerules = {
			{ match = "%.lua$", with = luafile, params = { baseDir = webDir } },
			{ match = "^/tome%-images/.*", with = hfile, params = {baseDir = "/data/gfx/", ignore='^/tome%-images'} },
			{ match = ".", with = hfile, params = {baseDir = webDir} },
		} 

		xavante.HTTP{
			server = {host = "*", port = 2357},
			
			defaultHost = {
				rules = simplerules
			},
		}
		xavante.first()
		self.inited = true
	end
	core.game.forbidIdleMode(true)
	self.running = true
	game.log("#PURPLE#Remote Designer enabled")
end

function _M:stop()
	core.game.forbidIdleMode(false)
	self.running = false
	game.log("#PURPLE#Remote Designer disabled")
end

function _M:toggle()
	self.running = not self.running
	if self.running then
		self:start()
		core.game.openBrowser("http://localhost:2357/index.html")
		-- core.game.openBrowser("http://localhost:2357/npc/editor.lua")
	else
		self:stop()
	end
end

function _M:tick()	
	if self.running then xavante.step() return true end
end
