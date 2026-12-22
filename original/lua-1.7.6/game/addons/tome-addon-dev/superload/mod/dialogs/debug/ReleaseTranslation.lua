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
local Textzone = require "engine.ui.Textzone"
local Module = require "engine.Module"
local FSHelper = require "engine.i18nhelper.FSHelper"
local ArrangeText = require "engine.i18nhelper.ArrangeText"

module(..., package.seeall, class.inherit(engine.ui.Dialog))
function _M:init()
	self:generateList()
	engine.ui.Dialog.init(self, _t"Choose addon", 1, 1)
    local dialog_txt = Textzone.new{auto_width=true, auto_height=true,
    text = (_t[[Choose the addon you want to copy translation file to.]])}
	local list = List.new{width=400, height=500, list=self.list, fct=function(item) self:use(item) end}

	self:loadUI{
        {left=0, top=0, ui=dialog_txt},
		{left=0, top=dialog_txt.h+20, ui=list},
	}
	self:setupUI(true, true)

	self.key:addCommands{ __TEXTINPUT = function(c) if self.list and self.list.chars[c] then self:use(self.list[self.list.chars[c]]) end end}
	self.key:addBinds{ EXIT = function() game:unregisterDialog(self) end, }
end

function _M:use(item)
    if not item then return end
    local add = item.add
    local function err(error)
        Dialog:simplePopup(_t"Failure", ("Fail when copying file to %s:\n%s"):tformat(add.dir, error))
        error_copy = true
    end
    ArrangeText:arranges(false, true)
    local restore = fs.getWritePath()
    local locale = config.settings.locale
    local wp = FSHelper.locale_working_path
    xpcall(function()
        fs.setWritePath(fs.getRealPath("/addons"))
        local dir = add.dir:gsub("/addons/", "/")
        local output_file = dir .. "/data/locales/"..locale..".lua"
        FSHelper.write_file(output_file, ('locale "%s"\n'):format(locale))
        for part_name, _ in pairs(FSHelper.parts) do
            local header_text = ([[
------------------------------------------------
-- %s
------------------------------------------------
]]):format(part_name)
            FSHelper.write_file(output_file, header_text, true)
            FSHelper.copy_file(wp .. part_name .. ".copy.lua", output_file, true)
            FSHelper.copy_file(wp .. part_name .. ".lua", output_file, true)
        end
    end, err)
    fs.setWritePath(restore)
    game:unregisterDialog(self)
    Dialog:simplePopup(_t"Success", ("Translation text copied to %s\nLogs written to %s"):tformat(fs.getRealPath(add.dir .. "/data/locales/"..locale..".lua"), fs.getRealPath(wp .. "i18n.log")))
end

function _M:generateList()
    local list = {}
    for addon_name, add in pairs(game.__mod_info.addons) do
        if not add.teaac and not add.teaa then
            list[#list+1] = {name=("%s(%s)"):format(add.long_name, add.short_name), add=add}
        end
    end
	self.list = list
end
