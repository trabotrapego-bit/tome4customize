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
local Textzone = require "engine.ui.Textzone"
local ListColumns = require "engine.ui.ListColumns"
local Module = require "engine.Module"
local FSHelper = require "engine.i18nhelper.FSHelper"
local ArrangeText = require "engine.i18nhelper.ArrangeText"
local Button = require "engine.ui.Button"

module(..., package.seeall, class.inherit(engine.ui.Dialog))

function _M:init()
    Dialog.init(self, _t"DEBUG -- Choose game parts", game.w * 0.5, math.max(450, game.h * 0.6))
    local now_top = 0
    self.dialog_txt = Textzone.new{auto_width=true, auto_height=true,
    text = (_t[[Choose game parts you want to translated.
Unchecked parts will not be scanned, rearranged or released.
Your configuration will be lost after closing the game.
]])}
    self.addonChecked = {}
    for part_name, _ in pairs(FSHelper.all_parts) do
        self.addonChecked[part_name] = false
    end
    for part_name, _ in pairs(FSHelper.parts) do
        self.addonChecked[part_name] = true
    end
    self.addon_list_c = ListColumns.new{
        height = self.ih - self.dialog_txt.h,
        width = game.w * 0.5,
        scrollbar=true, sortable=false,
        columns={
            {name=_t"Checked", width=20, display_prop="checked"},
            {name=_t"Short name", width=40, display_prop="short_name"},
            {name=_t"Long Name", width=50, display_prop="long_name"},
        },
        fct=function(item)
            self:flipPart(item.short_name)
        end,
        list = {}
    }
    self.all_btn = Button.new{text=_t"Flip All", fct=function() self:flipAll() end}
    self.done_btn = Button.new{text=_t"Finish", fct=function() self:done() end}
    self:loadUI({
        {left=0, top=0, ui=self.dialog_txt},
        {left=0, top=self.dialog_txt, ui=self.addon_list_c},
        {left=0, bottom=0, ui=self.all_btn},
        {right=0, bottom=0, ui=self.done_btn}
    })
    self:refreshList()
    self:setupUI(true, true)

	self.key:addBinds{
		EXIT = function() game:unregisterDialog(self) end,
	}
end
function _M:refreshList()
    self.addon_item_list = {}
    for part_name, part in pairs(FSHelper.all_parts) do
        self.addon_item_list[#self.addon_item_list+1] = {
            checked = self.addonChecked[part_name] and _t"enabled" or _t"disabled",
            short_name = part_name,
            long_name = part.long_name
        }
    end
    self.addon_list_c:setList(self.addon_item_list)
end
function _M:flipPart(part_name)
    self.addonChecked[part_name] = not self.addonChecked[part_name]
    self:refreshList()
end
function _M:flipAll()
    for part_name, _ in pairs(FSHelper.all_parts) do
        self.addonChecked[part_name] = not self.addonChecked[part_name]
    end
    self:refreshList()
end
function _M:done()
    local new_parts = {}
    for part_name, state in pairs(self.addonChecked) do
        if state then
            new_parts[part_name] = FSHelper.all_parts[part_name]
        end
    end
    FSHelper.parts = new_parts
    game:unregisterDialog(self)
end