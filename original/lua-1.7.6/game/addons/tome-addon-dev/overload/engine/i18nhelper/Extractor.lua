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
require "Json2"

local Parser = require 'luafish.parser'
local p = Parser()
local FSHelper = require "engine.i18nhelper.FSHelper"
local lpeg = require 'lpeg'
local Dialog = require "engine.ui.Dialog"

local MARK_SEPRATOR = "$$$"
module(..., package.seeall, class.make)

function string.capitalize(str)
	if #str > 1 then
		return string.upper(str:sub(1, 1))..str:sub(2)
	elseif #str == 1 then
		return str:upper()
	else
		return str
	end
end

function __genOrderedIndex( t )
    local orderedIndex = {}
    for key in pairs(t) do
        table.insert( orderedIndex, key )
    end
    table.sort( orderedIndex )
    return orderedIndex
end

function orderedNext(t, state)
    -- Equivalent of the next function, but returns the keys in the alphabetic
    -- order. We use a temporary ordered key table that is stored in the
    -- table being iterated.

    local key = nil
    --print("orderedNext: state = "..tostring(state) )
    if state == nil then
        -- the first time, generate the index
        t.__orderedIndex = __genOrderedIndex( t )
        key = t.__orderedIndex[1]
    else
        -- fetch the next value
        for i = 1,table.getn(t.__orderedIndex) do
            if t.__orderedIndex[i] == state then
                key = t.__orderedIndex[i+1]
            end
        end
    end

    if key then
        return key, t[key]
    end

    -- no more value to return, cleanup
    t.__orderedIndex = nil
    return
end

function orderedPairs(t)
    -- Equivalent of the pairs() function on tables. Allows to iterate
    -- in order
    return orderedNext, t, nil
end

_M.log_alias = {
	log = {1},
	logSeen = {2, 3},
	logCombat = {2, 3},
	logPlayer = {2},
	logMessage = {5},
	delayedLogMessage = {4},
	say = {2},
	saySimple = {2},
	easing = {3},
	easingSimple = {3},
}
_M.newTalent_alias = {
	newTalent = true,
	newInscription = true,
	uberTalent = true,
}
function _M:explore(locales, file, ast)
	for i, e in ipairs(ast) do
		if type(e) == "table" then
			if e.tag == "Id" and e[1] == "_t" then
				local en = ast[i+1]
				if en and type(en) == "table" and en.tag == "ExpList" and type(en[1]) == "table" and en[1].tag == "String" then
					local tag = "_t"
					if en[2] and type(en[2]) == "table" and en[2].tag == "String" then
						tag = en[2][1]
					end
					locales[#locales+1] = {text=en[1][1], line=en[1].nline, type=tag}
				end
			elseif e.tag == "String" and e[1] == "tformat" and i == 2 then
				local en = ast[i-1]
				if en and type(en) == "table" and en.tag == "Paren" and type(en[1]) == "table" then
					local sn = en[1]
					if sn.tag == "String" and sn[1] then
						locales[#locales+1] = {text=sn[1], line=sn.nline, type="tformat"}
					end
				end
			elseif e.tag == "Id" and self.newTalent_alias[e[1]] then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="talent name"}
					end
				end end
			elseif e.tag == "Id" and e[1] == "newTalentType" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "type" then
						local cat = p[2][1]:gsub("/.*", "")
						locales[#locales+1] = {text=cat, line=p[2].nline, type="talent category"}
					end
				end end
			elseif e.tag == "Id" and e[1] == "newEntity" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity name"}
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "short_name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity short_name"}
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "type" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity type"}
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "subtype" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity subtype"}
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "keywords" then
						for _, q in ipairs(p[2]) do
							if q[1].tag == "String" then
								locales[#locales+1] = {text=q[1][1], line=p[2].nline, type="entity keyword"}
							end
						end
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "combat" then
						for _, q in ipairs(p[2]) do
							if q.tag == "Field" and q[1].tag == "String" and q[1][1] == "talented" then
								locales[#locales+1] = {text=q[2][1], line=p[2].nline, type="entity combat talented"}
							end
						end
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "on_slot" then
						if(p[2].tag == "String") then
							locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity on slot"}
						end
					end
				end end
			elseif e.tag == "Id" and e[1] == "newIngredient" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity name"}
					elseif p[1] and p[2] and p.tag == "Field" and p[1][1] == "type" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="entity type"}
					end
				end end
			elseif e.tag == "Id" and e[1] == "newAchievement" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="achievement name"}
					end
				end end
			elseif e.tag == "Id" and e[1] == "newBirthDescriptor" then
				local en = ast[i+1]
				local dname, name = nil, nil
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						name = p[2]
					end
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "display_name" then
						dname = p[2]
					end
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "cosmetic_options" then
						for _, q in ipairs(p[2]) do
							if q[1].tag == "String" then
								local name = q[1][1]:gsub("_", " "):capitalize()
								locales[#locales+1] = {text=name, line=p[2].nline, type="birth facial category"}
							end
						end
					end
				end end
				if dname then
					locales[#locales+1] = {text=dname[1], line=dname.nline, type="birth descriptor name"}
				elseif name then
					locales[#locales+1] = {text=name[1], line=name.nline, type="birth descriptor name"}
				end
			elseif e.tag == "Id" and e[1] == "newGem" then
				local en = ast[i+1]
				if en[1].tag == "String" then
					local name = en[1][1]:lower()
					local a_name = "alchemist "..en[1][1]:lower()
					local subtype = en[5][1]
					locales[#locales+1] = {text=name, line=en.nline, type="entity name"}
					locales[#locales+1] = {text=a_name, line=en.nline, type="entity name"}
					locales[#locales+1] = {text=subtype, line=en.nline, type="entity subtype"}
				end
			elseif e.tag == "Id" and e[1] == "newEffect" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "subtype" then
						for _, q in ipairs(p[2]) do
							if q[1].tag == "String" then
								locales[#locales+1] = {text=q[1][1], line=p[2].nline, type="effect subtype"}
							end
						end
					end
				end end
			elseif e.tag == "Id" and e[1] == "floorEffect" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "desc" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="floorEffect desc"}
					end
				end end
			elseif e.tag == "Id" and e[1] == "newLore" then
				local en = ast[i+1]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "category" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="newLore category"}
					end
				end end
			elseif e.tag == "VarList" and e[1].tag == "Id" and e[1][1] == "load_tips" then
				if file:find("init.lua$") then 
					local en = ast[i+1][1]
					if en then for _, v in ipairs(en) do 
						for _, p in ipairs(v[2]) do if p.tag == "Field" and p[1][1]=="text" then
							local text = p[2][1]
							locales[#locales+1] = {text=text, line=p[2].nline, type="init.lua load_tips"}
						end end
					end end
				end
			elseif e.tag == "VarList" and e[1].tag == "Id" and e[1][1] == "description" then
				if file:find("init.lua$") then 
					local en = ast[i+1][1]
					local text = en[1]
					locales[#locales+1] = {text=text, line=en.nline, type="init.lua description"}
				end
			elseif e.tag == "VarList" and e[1].tag == "Id" and e[1][1] == "long_name" then
				if file:find("init.lua$") then 
					local en = ast[i+1][1]
					local text = en[1]
					locales[#locales+1] = {text=text, line=en.nline, type="init.lua long_name"}
				end
			elseif e.tag == "Invoke" and e[1].tag == "Id" and e[1][1] == "ActorStats" and e[2].tag == "String" and e[2][1] == "defineStat" then
				local en = e[3]
				if en and type(en) == "table" and en.tag == "ExpList" and en[1].tag == "String" and en[2].tag == "String" then
					locales[#locales+1] = {text=en[1][1], line=e.nline, type="stat name"}
					locales[#locales+1] = {text=en[2][1], line=e.nline, type="stat short_name"}
				end
			elseif e.tag == "Invoke" and self.log_alias[e[2][1] ] then
				local en = e[3]
				local log_type = e[2][1]
				local orders = self.log_alias[log_type]
				for _, order in ipairs(orders) do
					if en and type(en) == "table" and en.tag == "ExpList" and type(en[order]) == "table" and en[order].tag == "String" then
						locales[#locales+1] = {text=en[order][1], line=en[order].nline, type=log_type}
					end
				end
			elseif e.tag == "Call" and e[1][2] and self.log_alias[e[1][2][1] ] then
				local en = e[2]
				local log_type = e[1][2][1]
				local orders = self.log_alias[log_type]
				for _, order in ipairs(orders) do
					if en and type(en) == "table" and en.tag == "ExpList" and type(en[order]) == "table" and en[order].tag == "String" then
						locales[#locales+1] = {text=en[order][1], line=en[order].nline, type=log_type}
					end
				end
			elseif e.tag == "Invoke" and
			    e[1] and e[1].tag == "Index" and e[1][1] and e[1][1][1] == "engine" and e[1][1].tag == "Id" and e[1][2][1] == "Faction" and e[1][2].tag == "String" and
			    e[2] and e[2].tag == "String" and e[2][1] == "add" then
				local en = e[3]
				if en then for j, p in ipairs(en[1]) do
					if p[1] and p[2] and p.tag == "Field" and p[1][1] == "name" then
						locales[#locales+1] = {text=p[2][1], line=p[2].nline, type="faction name"}
					end
				end end
			end
			_M:explore(locales, file, e)
		end
	end
end
function _M:loadDefinition(file, env)
	if not fs.exists(file) then return end
	local f, err = loadfile(file)
	if not f and err then error(err) end
	setfenv(f, setmetatable(env or {
		section = function()end,
		tDef = function(ln, source, tag)
			local flag = source .. MARK_SEPRATOR .. tag
			self.old_translation_idx[flag] = true
		end
    }, {__index=_G}))
	f()
end
function _M:handle_locales(locales, file, iof, part_name)
    local section_name = file:gsub(FSHelper.tempfs_path:gsub('%W','%%%1'), part_name .. "/"):gsub("//", "/")
	local locale_dedup = {}
    local locale_map = {}
	for _, s in ipairs(locales) do
		if type(s.text) == "string" then
			local tag = s.text .. MARK_SEPRATOR .. s.type
			if not locale_map[tag] then
				locale_map[tag] = true
				locale_dedup[#locale_dedup+1] = s
			end
		end
    end
    iof:write('------------------------------------------------\n')
	iof:write(('section %q\n\n'):format(section_name))
	for _, s in ipairs(locale_dedup) do
		local tag = s.text .. MARK_SEPRATOR .. s.type
		if self.old_translation_idx[tag] then
			iof:write(('tDef(%d, %q, %q) -- \n'):format(s.line, s.text, s.type))
		else
			iof:write(('tDef(%d, %q, %q, true) -- \n'):format(s.line, s.text, s.type))
		end
    end
    iof:write("\n\n")
end
function explore_chat_json(locales, data)
	for nodeid, node in orderedPairs(data) do
		if type(node) == "table" then
			if nodeid == "data" then
				for key, value in pairs(node) do
					if (key == "chat" or key:find("^answer")) and type(value) == "string" then
						locales[#locales+1] = {text=value, line=#locales, type="chat"}
					end
				end
			end
			explore_chat_json(locales, node)
		end
	end
end

function _M:handle_file_lua(file, iof, part_name)
	local function err(error)
		game.log("Luafish parse error on file %s: %s", file, error)
	end
    local function parsefunc()
        return p:parse(file)
    end
    local ok, parsed = xpcall(parsefunc, err)
    local locales = {}
    if not ok then
        return false
    end
	_M:explore(locales, file, parsed)
	self:handle_locales(locales, file, iof, part_name)
    return true
end

function _M:handle_file_chat(file, iof, part_name)
	local fdata = fs.readAll(file)
	if not fdata then game.log("error reading file %s", file) return end
	local data = json.decode(fdata)
	local locales = {}
	explore_chat_json(locales, data)
	self:handle_locales(locales, file, iof, part_name)
	return true
end

function _M:handle_folder(part_name, path, output_filename)
	lpeg.setmaxstack(3000)
	local iof = fs.open(output_filename, "w")
	if iof then
		core.wait.enableManualTick(true)
		local function handle_file_warpped(f)
			if f:find("%.lua$") then
				self:handle_file_lua(f, iof, part_name)
			elseif f:find("%.chat$") then
				self:handle_file_chat(f, iof, part_name)
			end
			core.wait.manualTick(1)
		end
		FSHelper.callOnAllFiles(path, handle_file_warpped)
		iof:close()
	else
		game.log("Error writing file %s", output_filename)
	end
end

function _M:handleAll(silent)
	FSHelper:calcHashList()
	local md5_path = FSHelper.extracted_text_path .. "md5s.cfg"
	local f, err = loadfile(md5_path)
	cached_md5 = f and f() or {}

	local parts = FSHelper.parts
	for part_name, part in pairs(parts) do 
		if cached_md5[part_name] and cached_md5[part_name] == part.md5 then
			game.log("MD5 matched for part %s, skipped.", part_name)
		else
			local pathname = FSHelper.tempfs_path
			local filename = FSHelper.extracted_text_path .. part_name .. ".lua"
			self.old_translation_idx = {}
			if fs.exists(filename) then
				self:loadDefinition(filename)
				local backup_fn = FSHelper.extracted_text_path .. "backup/" .. part_name .. ".lua"
				FSHelper.copy_file(filename, backup_fn)
			end
			local popup = require("engine.ui.Dialog"):simpleWaiter(_t"Extracting text", ("Processing source code of %s"):tformat(part_name), nil, nil)
			FSHelper:callFuncInTempfs(part_name, function ()
				self:handle_folder(part_name, pathname, filename)
			end)
			popup:done()
		end
	end
	local md5s = {}
	for k, v in pairs(cached_md5) do
		md5s[k] = v
	end
	for k, v in pairs(parts) do
		md5s[k] = v.md5
	end
	local lines = {}
	lines[#lines+1] = "local cached_md5 = {}"
	for k, v in pairs(md5s) do
		lines[#lines+1] = ('cached_md5["%s"] = "%s"'):format(k, v)
	end
	lines[#lines+1] = "return cached_md5"
	local f = fs.open(md5_path, "w")
	if f then
		f:write(table.concat(lines, "\n"))
		f:close()
	end
    if not silent then
        Dialog:simplePopup(_t"Success", _t"Translation text extracted.")
    end
end


return _M