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
local Module = require "engine.Module"
module(..., package.seeall, class.make)

function _M:scanParts()
    local parts = {}
    local engine_path = fs.getRealPath("/engine/init.lua"):gsub("/engine/init.lua", ""):gsub("\\engine\\init.lua", "")
    parts["engine"] = {path=engine_path, mode=engine_path:find(".teae", 1, true) and "teae" or "dir", long_name="T-Engine 4"}
    local moduleList = Module:listModules(true)
    local function proc_mod(mod)
        local mod_name = mod.short_name
        if mod.team then
            parts["mod-"..mod_name] = {path=fs.getRealPath(mod.team), mode="team", long_name=mod.long_name}
        else
            parts["mod-"..mod_name] = {path=fs.getRealPath(mod.dir), mode="dir",long_name=mod.long_name}
        end
    end
    for _, mod_s in ipairs(moduleList) do
        local mod_name = mod_s.short_name
        local mod = moduleList[mod_name]
        proc_mod(mod)
    end
    proc_mod(game.__mod_info)
    for addon_name, add in pairs(game.__mod_info.addons) do
        if not addon_name:find("i18n_", 1, true) then
            local addon_path, mode
            if add.teaac then
                addon_path = "subdir:/"..add.teaac.."/|"..fs.getRealPath(add.teaa) 
                mode = "teaac"
            elseif add.teaa then
                addon_path = "subdir:/|"..fs.getRealPath(add.teaa)
                mode = "teaa"
            else
                addon_path = fs.getRealPath(add.dir)
                mode = "dir"
            end
            parts[game.__mod_info.short_name.. "-" .. addon_name] = {path=addon_path, mode=mode, long_name=add.long_name}
        end
    end
    self.all_parts = parts
    return table.keys(parts)
end

function _M:init()
    self.tempfs_path = "/i18n-tempfs/"
    self.working_path = "/user-i18n/"
    self.working_path_real = fs.getRealPath(self.working_path)
    self.extracted_text_path = self.working_path .. "extracted-text/"
    self.locale_working_path = self.working_path .. config.settings.locale .. "/"
    self.cached_md5 = nil
    fs.mkdir(self.extracted_text_path)
    fs.mkdir(self.locale_working_path)
    local parts = self:scanParts()
    self.parts = {}
    for _, part_name in ipairs(parts) do
        self.parts[part_name] = self.all_parts[part_name]
    end
end

function callOnAllFiles(dir, func)
    for i, file in ipairs(fs.list(dir)) do
        local f = dir.."/"..file
        if file:prefix(".") or file == "locales" then
            -- ignored
        elseif fs.isdir(f) then
            callOnAllFiles(f, func)
        else
            func(f)
        end
    end
end

_M.callOnAllFiles = callOnAllFiles

function _M:checkFolderMD5(path)
    local md5 = require "md5"
    local md5s = {}
    local function checkMD5(f)
        if not f:find("%.lua$") and not f:find("%.chat$") then
            return
        end
        local fff = fs.open(f, "r")
        if fff then
            local data = fff:read(10485760)
            if data and data ~= "" then
                md5s[#md5s+1] = f..":"..md5.sumhexa(data)
            end
            fff:close()
        end
    end
    _M.callOnAllFiles(path, checkMD5)
    table.sort(md5s)
    return md5.sumhexa(table.concat(md5s))
end
local function prepare_dir(path)
    local dir = path:sub(1, path:find("/[^/]*$") -1)
    fs.mkdir(dir)
end
_M.prepare_dir = prepare_dir
local function copy_file(src, dst, append)
    if fs.exists(src) then
        prepare_dir(dst)
        local fi = fs.open(src, "r")
        local fo = fs.open(dst, append and "a" or "w")
        while true do
            data = fi:read(1048576)
            if not data then break end
            fo:write(data)
        end
        fi:close()
        fo:close()
    end
end
_M.copy_file = copy_file
local function write_file(dst, data, append)
    prepare_dir(dst)
    local fo = fs.open(dst, append and "a" or "w")
    fo:write(data)
    fo:close()
end
_M.write_file = write_file

function _M:callFuncInTempfs(part_name, func)
    local part = self.parts[part_name]
    if not part.path then return false end
    local allmounts = fs.getSearchPath(true)
    fs.reset()
    fs.mount(engine.homepath, "/")
    fs.mount(part.path, self.tempfs_path)
    local function err(error)
		game.log("Error %s", error)
	end
    xpcall(func, err)
    fs.reset()
    fs.mountAll(allmounts)
    return true
end

function _M:calcHashList()
    if self.cached_md5 then
        return
    end
    for part_name, part in pairs(self.parts) do
        local popup = require("engine.ui.Dialog"):simpleWaiter(_t"Calculating MD5", ("Calculating MD5 for %s"):tformat(part_name))
	    core.display.forceRedraw()
        _M:callFuncInTempfs(part_name, function()
            part.md5 = _M:checkFolderMD5(self.tempfs_path)
        end)
        popup:done()
    end
    self.cached_md5 = true
end


return _M