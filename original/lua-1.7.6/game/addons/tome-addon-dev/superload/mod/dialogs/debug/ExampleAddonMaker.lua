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
local FSHelper = require "engine.i18nhelper.FSHelper"
local Dialog = require "engine.ui.Dialog"
local Textzone = require "engine.ui.Textzone"
local Textbox = require "engine.ui.Textbox"
local Button = require "engine.ui.Button"
module(..., package.seeall, class.inherit(Dialog))

function _M:init()
    Dialog.init(self, _t"DEBUG -- Create Translation Addon", 1, 1)
    local tops={0} self.tops = tops
    local dialog_txt = Textzone.new{auto_width=true, auto_height=true,
    text = (_t[[
]])}
    tops[#tops+1]=tops[#tops] + dialog_txt.h + 10
    self._locale_name = config.settings.locale or "en_US"
    local lc_box = Textbox.new{title=_t"#LIGHT_GREEN#Locale Code:#LAST# ", text=self._locale_name, chars=10, max_len=10,
    fct=function(text) self._locale_name = text end,
    on_change=function(text) self._locale_name = text end}
    self.lc_box = lc_box
    tops[#tops+1]=tops[#tops] + lc_box.h + 10
    self._language_name = "English"
    local lang_box = Textbox.new{title=_t"#LIGHT_GREEN#Language Name:#LAST# ", text=self._language_name, chars=50, max_len=50,
    fct=function(text) self._language_name = text end,
    on_change=function(text) self._language_name = text end}
    self.lang_box = lang_box
    tops[#tops+1]=tops[#tops] + lang_box.h + 10
    local done_btn = Button.new{text=_t"Finish", fct=function() self:createAddon() end}
    local cancel_btn = Button.new{text=_t"Cancel", fct=function() game:unregisterDialog(self) end}
    tops[#tops+1]=tops[#tops] + done_btn.h + 10
    self:loadUI{
        {left=0, top=tops[1], ui=dialog_txt},
        {left=0, top=tops[2], ui=lc_box},
        {left=0, top=tops[3], ui=lang_box},
        {left=0, top=tops[4], ui=done_btn},
        {right=0, top=tops[4], ui=cancel_btn},
    }
	self:setFocus(lang_box)
    self:setupUI(true, true)
    self.key:addBinds{ EXIT = function()
        game:unregisterDialog(self) 
    end}
end

function _M:prepare_addon_files(t)
    local files = {}
    files[#files+1] = {path="init.lua", content=([=[
long_name = "%s"
short_name = "%s"
for_module = "tome"
version = {%s}
weight = 1
author = { "DarkGod", "darkgod@te4.org" }
homepage = "http://te4.org/"
description = [[%s translation.]]
hooks = true
data = true
]=]):format(t.language_name, t.addon_name, t.gameversion, t.language_name)}
    files[#files+1] = {path="hooks/load.lua", content=([=[
local class = require"engine.class"

class:bindHook("I18N:listLanguages", function(self, data)
    data.list[#data.list+1] = {name = "%s", locale="%s"}
end)
]=]):format(t.language_name, t.locale_name)}
    return files
end

function _M:createAddon()
    local locale_name = self._locale_name or "en_US"
    local addon_name = "i18n_" .. locale_name
    local addon_foldername = game.__mod_info.short_name .. "-" .. addon_name
    if fs.exists("/addons/"..addon_foldername .. "/init.lua") then
        Dialog:simplePopup(_t"Failure", ("Addon %s already exists"):tformat(addon_foldername))
        return
    end
    local mod_version = game.__mod_info.version
    local t = {
        addon_name = addon_name,
        locale_name = locale_name,
        language_name = self._language_name or "English",
        gameversion = ("%d,%d,%d"):format(mod_version[1], mod_version[2], mod_version[3])
    }
    local error_copy
    local function err(error)
        Dialog:simplePopup(_t"Failure", ("Fail when copying file to /addons/%s:\n%s"):tformat(addon_foldername, error))
        error_copy = true
    end
    local restore = fs.getWritePath()
    xpcall(function()
        local file_list = self:prepare_addon_files(t)
        fs.setWritePath(fs.getRealPath("/addons"))
        for _, file in ipairs(file_list) do
            FSHelper.write_file(addon_foldername .. "/" .. file.path, file.content)
        end
    end, err)
    fs.setWritePath(restore)
    game:unregisterDialog(self)
    if error_copy then return end
    local result_text = ("Addon %s successfully created\nNewly created addon is stored in %s"):tformat(addon_foldername, fs.getRealPath("/addons/"..addon_foldername))
    if locale_name == config.settings.locale then
        Dialog:simplePopup(_t"Success", result_text)
    else
        result_text = result_text .. ("\nToME4 is about to relaunch and change locale to %s, proceed?"):tformat(locale_name)
        Dialog:yesnoLongPopup(_t"Success", result_text, math.max(700, game.w*0.75), function(ret)
        if ret then
            game:saveSettings("locale", ("locale = %q\n"):format(locale_name))
            config.settings.locale = locale_name
            game:saveGame()
	        util.showMainMenu(false, nil, nil, game.__mod_info.short_name, game.save_name, false)	
        end end)
    end
end
