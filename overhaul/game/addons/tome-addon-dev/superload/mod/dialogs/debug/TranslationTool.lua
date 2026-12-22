-- ToME - Tales of Maj'Eyal
-- Copyright (C) 2009 - 2020 Nicolas Casalini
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
local Dialog = require "engine.ui.Dialog"
local List = require "engine.ui.List"
local Module = require "engine.Module"
local FSHelper = require "engine.i18nhelper.FSHelper"
local Extractor = require "engine.i18nhelper.Extractor"
local ArrangeText = require "engine.i18nhelper.ArrangeText"
local GetText = require "engine.dialogs.GetText"

module(..., package.seeall, class.inherit(engine.ui.Dialog))
function _M:init()
	self:generateList()
	engine.ui.Dialog.init(self, _t"Translation Toolkit", 1, 1)

	local list = List.new{width=400, height=500, list=self.list, fct=function(item) self:use(item) end}

	self:loadUI{
		{left=0, top=0, ui=list},
	}
	self:setupUI(true, true)

	self.key:addCommands{ __TEXTINPUT = function(c) if self.list and self.list.chars[c] then self:use(self.list[self.list.chars[c]]) end end}
	self.key:addBinds{ EXIT = function() game:unregisterDialog(self) end, }
end

function _M:use(item)
	if not item then return end
	game:unregisterDialog(self)

	if item.dialog then
		local d = require("mod.dialogs.debug."..item.dialog).new()
		game:registerDialog(d)
		return
	elseif item.class then
		package.loaded["mod.dialogs.debug."..item.class] = nil
		local d = require("mod.dialogs.debug."..item.class).new(item)
		d:run()
		return
	end

	local act = item.action

	local stop = false
	if act == "change_locale" then
		local d = GetText.new(_t"Change locale", _t"Enter locale code", 1, 10, function(locale_name)
            game:saveSettings("locale", ("locale = %q\n"):format(locale_name))
            config.settings.locale = locale_name
            game:saveGame()
	        util.showMainMenu(false, nil, nil, game.__mod_info.short_name, game.save_name, false)	
		end)
		game:registerDialog(d)
	elseif act == "extract" then
		Extractor:handleAll()
	elseif act == "arrange" then
		ArrangeText:arranges()
	elseif act == "check" then
		ArrangeText:arranges(true)
	end
end

function _M:generateList()
	local list = {}
	list[#list+1] = {name=("Change working locale (current: %s)"):tformat(config.settings.locale), action="change_locale"}
	list[#list+1] = {name=_t"Create translation addon", dialog="ExampleAddonMaker"}
	list[#list+1] = {name=_t"Extract text index", action="extract"}
	list[#list+1] = {name=_t"Rearrange translation files", action="arrange"}
	list[#list+1] = {name=_t"Check translation files", action="check"}
	list[#list+1] = {name=_t"Release translation as addon", dialog="ReleaseTranslation"}
	list[#list+1] = {name=_t"Choose which part to translate", dialog="ChooseTranslationParts"}

	local chars = {}
	for i, v in ipairs(list) do
		v.name = self:makeKeyChar(i)..") "..v.name
		chars[self:makeKeyChar(i)] = i
	end
	list.chars = chars

	self.list = list
end

return _M