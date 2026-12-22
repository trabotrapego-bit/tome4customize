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
local lpeg = require 'lpeg'
local locale = config.settings.locale
local I18N = require "engine.I18N"
module(..., package.seeall, class.make)

local MARK_SEPRATOR = "$$$"


local function get(table, key, tag)
	tag = tag or "nil"
	table["nil"] = table["nil"] or {}
	table[tag] = table[tag] or {}
	if table[tag][key] then
		return table[tag][key]
	else
		return table["nil"][key]
	end
end

local function set(table, key, tag, value)
	tag = tag or "nil"
	table["nil"] = table["nil"] or {}
	table[tag] = table[tag] or {}
	table[tag][key] = value
	table["nil"][key] = value
end

function table.val_to_str ( v )
    if "string" == type( v ) then
      v = string.gsub( v, "\n", "\\n" )
      if string.match( string.gsub(v,"[^'\"]",""), '^"+$' ) then
        return "'" .. v .. "'"
      end
      return '"' .. string.gsub(v,'"', '\\"' ) .. '"'
    else
      return "table" == type( v ) and table.tostring( v ) or
        tostring( v )
    end
  end
  
  function table.key_to_str ( k )
    if "string" == type( k ) and string.match( k, "^[_%a][_%a%d]*$" ) then
      return k
    else
      return "[" .. table.val_to_str( k ) .. "]"
    end
  end
    
function table.tostring( tbl )
    local result, done = {}, {}
    for k, v in ipairs( tbl ) do
      table.insert( result, table.val_to_str( v ) )
      done[ k ] = true
    end
    for k, v in pairs( tbl ) do
      if not done[ k ] then
        table.insert( result,
          table.key_to_str( k ) .. "=" .. table.val_to_str( v ) )
      end
    end
    return "{" .. table.concat( result, "," ) .. "}"
end

function suitable_text(object)
    if type(object) == "string" then
        if object:find("\n") and not object:prefix("\n") then
            if object:find("[[", 1, true) then
                return "[=[" .. object .. "]=]"
            else
                return "[[" .. object .. "]]"
            end
        else
            return ("%q"):format(object)
        end
    elseif type(object) == "table" then
        return table.tostring(object)
    elseif object == nil then
        return "nil"
    else
        return tostring(object)
    end
end

function _M:log(style, ...)
    game.log(style, ...)
    self.logger:write(style:tformat(...))
end

function _M:cleanT()
    self.td_target = {}
    self.td_args = {}
    self.td_special = {}
    self.td_section = {}

    self.cur_section = nil
    
    self.sec_tsmark = {}
    self.sec_tsmark_list = {}
    self.global_tsmark = {}
    self.global_tsmark_list = {}
    self.cur_sec_tsmark = nil
    self.cur_sec_tsmark_list = nil

    self.cur_file_sections = {}
    self.tdefs = {}
    self.cur_tdefs = nil
end
function _M:cleanTDef()
    self.cur_file_sections = {}
    self.tdefs = {}
    self.cur_tdefs = nil
end

function _M:changeSection(section)
    if self.cur_section == section then
        return
    end
    self.cur_section = section
    self.cur_file_sections[#self.cur_file_sections+1] = section
    self.tdefs[section] = self.tdefs[section] or {}
    self.sec_tsmark[section] = self.sec_tsmark[section] or {}
    self.sec_tsmark_list[section] = self.sec_tsmark_list[section] or {}
    self.cur_tdefs = self.tdefs[section]
    self.cur_sec_tsmark = self.sec_tsmark[section]
    self.cur_sec_tsmark_list = self.sec_tsmark_list[section]
end

local err_msg = nil
local function patt_error (s, i)
    local msg = (#s < i + 20) and s:sub(i)
                            or s:sub(i,i+20) .. "..."
    err_msg = ("[ERROR] format string error near '%s' of string %s\n"):tformat(msg, s)
end

local lpeg = require 'lpeg'
local PFmtPm = lpeg.S"+-"
local PFmtDigit = lpeg.R"09"^0
local PFmtSType = lpeg.S"svcq"
local PFmtDType = lpeg.S"dioxuX"
local PFmtFType = lpeg.S"eEfgG"
local PFmtS = lpeg.P"-"^-1 * PFmtDigit ^-1 * (PFmtDigit * ("." * PFmtDigit)^-1)^-1 * PFmtSType
local PFmtD = PFmtPm ^ -1 * PFmtDigit ^-1 * PFmtDType
local PFmtF = PFmtPm ^ -1 * (PFmtDigit * ("." * PFmtDigit)^-1)^-1 * PFmtFType
local PFmtPld = lpeg.C(PFmtS + PFmtD + PFmtF) + "%" + patt_error
local PFmtStr = "%" * PFmtPld
local PFmt = (PFmtStr+1)^0

function _M:checkTFormat(src, tgt, tag, args_order)
    local tformat_like_tags = {
        tformat = true, ["nil"]=true,
        log = true, logSeen = true, logCombat = true, logPlayer = true, logMessage = true, delayedLogMessage = true,
        say = true, saySimple = true, easing = true, easingSimple = true,
    }
    if not tformat_like_tags[tag] then
        return
    end
    err_msg = nil
    local src_s = {lpeg.match(PFmt, src)}
    local tgt_s = {lpeg.match(PFmt, tgt)}
    if err_msg then 
        self:log(err_msg:gsub("%%", "%%%%"))
        return
    end
    if #tgt_s == 1 and type(tgt_s[1]) == "number" then return end
    local checked = true
    if args_order then
        for k, v in ipairs(tgt_s) do
            if src_s[args_order[k]] ~= v then
                checked = false
            end
        end
    else
        for k, v in ipairs(tgt_s) do
            if src_s[k] ~= v then
                checked = false
            end
        end
    end
    if #src_s ~= #tgt_s then
        checked = false
    end
    if not checked then
        self:log([[[WARNING]Mismatched tformat string:
        Source: %s %s
        Target: %s %s (args=%s)
]], src, table.tostring(src_s), tgt, table.tostring(tgt_s), args_order and table.tostring(args_order) or "nil")
    end
end

function _M:loadT(source, target, tag, args, special)
    if source == target then
        return
    end
    tag = tag or "nil"
    if self.td_target[tag] and self.td_target[tag][source] and self.td_target[tag][source] ~= target then
        old_text = get(self.td_target, source, tag)
        self:log([[[WARNING]Mismatched translation for %s(%s): 
Last occurance: %s (from section %s)
Current occurance: %s (from section %s)
]], source, tag, old_text, get(self.td_section, source, tag),
        target, self.cur_section)
    else
        self:checkTFormat(source, target, tag, args)
        set(self.td_target, source, tag, target)
        set(self.td_section, source, tag, self.cur_section)
        if args then
            set(self.td_args, source, tag, args)
        end
        if special then
            set(self.td_special, source, tag, special)
        end
        local mark = source .. MARK_SEPRATOR .. tag
        if not self.cur_sec_tsmark[mark] then
            self.cur_sec_tsmark_list[#self.cur_sec_tsmark_list+1] = mark
            self.cur_sec_tsmark[mark] = true
        end
        if not self.global_tsmark[mark] then
            self.global_tsmark_list[#self.global_tsmark_list+1] = mark
            self.global_tsmark[mark] = true
        end
    end
end

function _M:loadTDef(ln, source, tag, isnew)
    self.cur_tdefs[#self.cur_tdefs+1] = {
        line = ln,
        source = source,
        tag = tag or "nil",
        isnew = isnew or false
    }
end

function _M:loadDefinition(file, env)
    if not fs.exists(file) then return end
	local f, err = loadfile(file)
	if not f and err then error(err) end
	setfenv(f, setmetatable(env or {
        section = function(section_name) self:changeSection(section_name) end,
        t = function(source, target, tag, args, special)
            self:loadT(source, target, tag, args, special)
        end,
        t_old = function(source, target, tag, args, special)
            self:loadT(source, target, tag, args, special)
        end,
        tDef = function(ln, source, tag, isnew)
            self:loadTDef(ln, source, tag, isnew)
        end
    }, {__index=_G}))
    f()
end

function _M:makeCopyFileScript()
    local script_head = [[import os
import re
def copy_file(locale, part, path):
    if part == "engine":
        path = path + "/data/locales/engine/" + locale + ".lua"
    else:
        path = path + "/data/locales/" + locale + ".lua"
    try:
        os.makedirs(re.sub(r"[^\\/]+\.[^\\/]+$", "", path), True)
    except FileExistsError:
        pass
    fo = open(path, "w", encoding="utf-8")
    fo.write('locale "' + locale + '"\n')
    if os.path.exists(part + ".copy.lua"):
        f = open(part + ".copy.lua", "r", encoding="utf-8")
        fo.write(f.read())
    if os.path.exists(part + ".lua"):
        f = open(part + ".lua", "r", encoding="utf-8")
        fo.write(f.read())
    fo.close()

]]
    local wp = FSHelper.locale_working_path
    local f = fs.open(wp .. "copy_files.py", "w")
    f:write(script_head)
    for part_name, part in pairs(FSHelper.parts) do
        f:write(("copy_file(%q, %q, %q)\n"):format(config.settings.locale, part_name, part.path))
    end
    f:close()
end

function _M:arranges(scan_only, silent)
    self:cleanT()
    local wp = FSHelper.locale_working_path
    local ep = FSHelper.extracted_text_path
    self.logger = fs.open(wp .. "i18n.log", "w")
    self:loadDefinition(wp .. "_t_append.lua")
    self:loadDefinition(wp .. "_not_merged.lua")
    if not fs.exists(wp .. "_t_append.lua") then
        FSHelper.write_file(wp .. "_t_append.lua", "\n")
    end
	local parts = FSHelper.parts
    for part_name, _ in pairs(parts) do
        self:loadDefinition(wp .. part_name .. ".lua")
    end
    if scan_only then
        self.logger:close()
        self.logger = nil
        if not silent then
            Dialog:simplePopup(_t"Success", ("Translation text checked.\nLogs written to %s"):tformat(fs.getRealPath(wp .. "i18n.log")))
        end
        return
    end
    local cur_locale_name, cur_locale, cur_locale_args, cur_locale_special = I18N:getLocalesData()
    local function tText(source, tag)
        local target, args, special = nil, nil, nil
        if get(self.td_target, source, tag) then
            target = get(self.td_target, source, tag) 
            args = get(self.td_args, source, tag)
            special = get(self.td_special, source, tag)
        else
            target = get(cur_locale, source, tag)
            args = get(cur_locale_args, source, tag)
            special = get(cur_locale_special, source, tag)
        end
        if special then
            return ("t(%s, %s, %s, %s, %s)"):format(suitable_text(source), suitable_text(target), suitable_text(tag), suitable_text(args), suitable_text(special))
        elseif args then
            return ("t(%s, %s, %s, %s)"):format(suitable_text(source), suitable_text(target), suitable_text(tag), suitable_text(args))
        elseif target then
            return ("t(%s, %s, %s)"):format(suitable_text(source), suitable_text(target), suitable_text(tag))
        else
            return ("t(%s, %s, %s)"):format(suitable_text(source), suitable_text(source), suitable_text(tag))
        end
    end
    for part_name, _ in pairs(parts) do
        self:cleanTDef()
        if part_name == "engine" then
            self:loadDefinition(wp .. "_tdef_append.lua")
        end
        self:loadDefinition(ep .. part_name .. ".lua")
        FSHelper.copy_file(wp .. part_name .. ".lua", wp .. "backup/" .. part_name .. ".lua")
        local f = fs.open(wp .. part_name .. ".lua", "w")
        for _, section in ipairs(self.cur_file_sections) do
            local normal, untranslated, new_text, old_text = {}, {}, {}, {}
            for _, t in ipairs(self.tdefs[section]) do
                local source, tag = t.source, t.tag
                local mark = source .. MARK_SEPRATOR .. tag
                self.sec_tsmark[section][mark] = nil
                self.global_tsmark[mark] = nil
                if get(self.td_target, source, tag) then
                    normal[#normal+1] = tText(source, tag)
                elseif t.isnew then
                    new_text[#new_text+1] = tText(source, tag)
                else
                    untranslated[#untranslated+1] = tText(source, tag)
                end
            end
            for _, mark in ipairs(self.sec_tsmark_list[section]) do 
                if self.sec_tsmark[section][mark] then
                    self.global_tsmark[mark] = nil
                    local l, r = mark:find(MARK_SEPRATOR, 1, true)
                    local source, tag = mark:sub(1, l-1), mark:sub(r+1)
                    old_text[#old_text+1] = tText(source, tag)
                end
            end
            if normal[1] or new_text[1] or untranslated[1] or old_text[1] then
                f:write(('------------------------------------------------\nsection "%s"\n\n'):format(section))
                f:write(table.concat(normal, "\n"))
                if new_text[1] then
                    f:write(_t"\n-- new text\n")
                    f:write("--[==[\n")
                    f:write(table.concat(new_text, "\n"))
                    f:write("\n--]==]\n")
                end
                if untranslated[1] then
                    f:write(_t"\n-- untranslated text\n")
                    f:write("--[==[\n")
                    f:write(table.concat(untranslated, "\n"))
                    f:write("\n--]==]\n")
                end
                if old_text[1] then
                    f:write(_t"\n-- old translated text\n")
                    f:write(table.concat(old_text, "\n"))
                end
                f:write("\n\n")
            end
        end
        f:close()
    end
    local f = fs.open(wp .. "_not_merged.lua", "w")
    f:write(('section ".not_merged"\n\n'))
    for _, mark in ipairs(self.global_tsmark_list) do
        if self.global_tsmark[mark] then
            local l, r = mark:find(MARK_SEPRATOR, 1, true)
            local source, tag = mark:sub(1, l-1), mark:sub(r+1)
            f:write(tText(source, tag) .. "\n")
        end
    end
    f:close()
    self.logger:close()
    self.logger = nil
    self:makeCopyFileScript()
    if not silent then
        Dialog:simplePopup(_t"Success", ("Translation text rearranged.\nLogs written to %s"):tformat(fs.getRealPath(wp .. "i18n.log")))
    end
end

return _M