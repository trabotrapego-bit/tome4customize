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

-----------------------------------------------------------------------------------------
-- Libraries
-----------------------------------------------------------------------------------------
function table.print_shallow(src, offset, ret)
	if type(src) ~= "table" then print("table.print has no table:", src) return end
	offset = offset or ""
	for k, e in pairs(src) do
		print(("%s[%s] = %s"):format(offset, tostring(k), tostring(e)))
	end
end

function table.print(src, offset, ret)
	if type(src) ~= "table" then print("table.print has no table:", src) return end
	offset = offset or ""
	for k, e in pairs(src) do
		-- Deep copy subtables, but not objects!
		if type(e) == "table" and not e.__ATOMIC and not e.__CLASSNAME then
			print(("%s[%s] = {"):format(offset, tostring(k)))
			table.print(e, offset.."  ")
			print(("%s}"):format(offset))
		else
			print(("%s[%s] = %s"):format(offset, tostring(k), tostring(e)))
		end
	end
end

function table.iprint(src, offset)
	offset = offset or ""
	for k, e in ipairs(src) do
		-- Deep copy subtables, but not objects!
		if type(e) == "table" and not e.__ATOMIC and not e.__CLASSNAME then
			print(("%s[%s] = {"):format(offset, tostring(k)))
			table.print(e, offset.."  ")
			print(("%s}"):format(offset))
		else
			print(("%s[%s] = %s"):format(offset, tostring(k), tostring(e)))
		end
	end
end

function setfenv(fn, env)
	local i = 1
	while true do
		local name = debug.getupvalue(fn, i)
		if name == "_ENV" then
			debug.upvaluejoin(fn, i, (function()
				return env
			end), 1)
			break
		elseif not name then
			break
		end

		i = i + 1
	end

	return fn
end

function string.unserialize(str)
	local f, err = load(str)
	if not f then print("[UNSERIALIZE] error", err) return nil end
	local t = {}
	setfenv(f, setmetatable(t, {__index={_G=t}}))
	local ok, err = pcall(f)
	if ok then return setmetatable(t, nil) else print("[UNSERIALIZE] error", err) return nil end
end

--- Returns a clone of a table
-- @param tbl The original table to be cloned
-- @param deep Boolean to determine if recursive cloning occurs
-- @param k_skip A table containing key values set to true if you want to skip them.
-- @return The cloned table.
function table.clone(tbl, deep, k_skip)
	if not tbl then return nil end
	local n = {}
	k_skip = k_skip or {}
	for k, e in pairs(tbl) do
		if not k_skip[k] then
			-- Deep copy subtables, but not objects!
			if deep and type(e) == "table" and not e.__ATOMIC and not e.__CLASSNAME then
				n[k] = table.clone(e, true, k_skip)
			else
				n[k] = e
			end
		end
	end
	return n
end

table.NIL_MERGE = {}

--- Merges two tables in-place.
-- The table.NIL_MERGE is a special value that will nil out the corresponding dst key.
-- @param dst The destination table, which will have all merged values.
-- @param src The source table, supplying values to be merged.
-- @param deep Boolean that determines if tables will be recursively merged.
-- @param k_skip A table containing key values set to true if you want to skip them.
-- @param k_skip_deep Like k_skip, except this table is passed on to the deep recursions.
-- @param addnumbers Boolean that determines if two numbers will be added rather than replaced.
function table.merge(dst, src, deep, k_skip, k_skip_deep, addnumbers)
	k_skip = k_skip or {}
	k_skip_deep = k_skip_deep or {}
	for k, e in pairs(src) do
		if not k_skip[k] and not k_skip_deep[k] then
			-- Recursively merge tables
			if deep and dst[k] and type(e) == "table" and type(dst[k]) == "table" and not e.__ATOMIC and not e.__CLASSNAME and not e.__inline_fct then
				table.merge(dst[k], e, deep, nil, k_skip_deep, addnumbers)
			-- Clone tables if into the destination
			elseif deep and not dst[k] and type(e) == "table" and not e.__ATOMIC and not e.__CLASSNAME and not e.__inline_fct then
				dst[k] = table.clone(e, deep, nil, k_skip_deep)
			-- Nil out any NIL_MERGE entries
			elseif e == table.NIL_MERGE then
				dst[k] = nil
			-- Add number entries if "add" is set
			elseif addnumbers and not dst.__no_merge_add and dst[k] and type(dst[k]) == "number" and type(e) == "number" then
				dst[k] = dst[k] + e
			-- Or simply replace/set with the src value
			else
				dst[k] = e
			end
		end
	end
	return dst
end

function table.mergeAppendArray(dst, src, deep, k_skip, k_skip_deep, addnumbers)
	-- Append the array part
	k_skip = k_skip or {}
	for i = 1, #src do
		k_skip[i] = true
		local b = src[i]
		if deep and type(b) == "table" then
			if b.__ATOMIC or b.__CLASSNAME then
				error("OBJECT CLONE UNSUPPORTED")
				-- b = b:clone()
			else
				b = table.clone(b, true)
			end
		end
		table.insert(dst, b)
	end
	-- Copy the table part
	return table.merge(dst, src, deep, k_skip, k_skip_deep, addnumbers)
end

function table.mergeAdd(dst, src, deep, k_skip, k_skip_deep)
	return table.merge(dst, src, deep, k_skip, k_skip_deep, true)
end

--- Merges additively the named fields and append the array part
-- Yes this is weird and you'll probably not need it, but the engine does :)
function table.mergeAddAppendArray(dst, src, deep, k_skip, k_skip_deep)
	return table.mergeAppendArray(dst, src, deep, k_skip, k_skip_deep, true)
end

function table.append(dst, src)
	for i = 1, #src do dst[#dst+1] = src[i] end
	return dst
end

function table.reverse(t)
	local tt = {}
	for i, e in ipairs(t) do tt[e] = i end
	return tt
end

function table.reversekey(t, k)
	local tt = {}
	for i, e in ipairs(t) do tt[e[k]] = i end
	return tt
end

function table.listify(t)
	local tt = {}
	for k, e in pairs(t) do tt[#tt+1] = {k, e} end
	return tt
end

function table.keys_to_values(t)
	local tt = {}
	for k, e in pairs(t) do tt[e] = k end
	return tt
end

function table.keys(t)
	local tt = {}
	for k, e in pairs(t) do tt[#tt+1] = k end
	return tt
end

function table.values(t)
	local tt = {}
	for k, e in pairs(t) do tt[#tt+1] = e end
	return tt
end

function importBase(t, base)
	local temp = table.clone(base, true, {uid=true, define_as = true})
	if base.onEntityMerge then base:onEntityMerge(temp) end
	table.mergeAppendArray(temp, t, true)
	t = temp
	-- t.base = nil
	return t
end

-----------------------------------------------------------------------------------------
-- App code
-----------------------------------------------------------------------------------------
local data = nil

-- Load the given data into this LuaData instance
function load_data(str)
	data = string.unserialize(str)
	-- table.print(data)
end
function recompute_fe_be()
	local fe, be = {}, {}
	data.__fullentities = fe
	data.__baseentities = be

	local defined = {}
	for i, e in ipairs(data) do if e.define_as then defined[e.define_as] = e end end

	for i, e in ipairs(data) do
		if e.base then
			fe[i] = importBase(e, defined[e.base])
			be[i] = defined[e.base]
		else
			fe[i] = table.clone(e, true)
		end
	end
	-- table.print(fe)
end
function load_entities(str, kind)
	load_data(str)
	recompute_fe_be()
end


function list_keys(...)
	local d = data
	for _, k in ipairs{...} do d = d[k] if not d then return nil end end
	local res = {}
	for k, _ in pairs(d) do if k ~= "__fullentities" and k ~= "__baseentities" then res[#res+1] = k end end
	return res
end

function get(...)
	local d = data	
	for _, k in ipairs{...} do d = d[k] if not d then break end end
	return d
end

function set(v, ...)
	-- Trying to set a value to be the same as the base? no need
	if v == get("__baseentities", ...) then v = nil end

	local d = data
	local path = {...}
	for i, k in ipairs(path) do
		-- print("--",i,k,d)
		if i < #path then
			-- print(" * continue")
			d = d[k]
			if not d then break end
		else
			-- print(" * set!", k, v)
			d[k] = v
		end
	end
	recompute_fe_be()
end

function tableInsert(key, val, ...)
	local d = get(...)
	if not key then
		table.insert(d, val)
	else
		table.insert(d, key, val)
	end
	recompute_fe_be()
	return key and key or #d
end

function tableRemove(key, ...)
	local d = get(...)
	table.remove(d, key)
	recompute_fe_be()
end

function dumpData(...)
	local d = get(...)
	table.print(d)
end

function getStatus(...)	
	if (select(1, ...)) ~= "__fullentities" then error("getStatus requires to work on __fullentities") end
	local dpath = {...} table.remove(dpath, 1)
	local bpath = {...} bpath[1] = "__baseentities"

	local d = get(table.unpack(dpath))
	local b = get(table.unpack(bpath))
	-- print("--==STATUS CHECK==--", ...)
	-- print("    ", d, "?=?", b)
	if     not b and d then return "new"
	elseif b and not d then return "inherit"
	elseif b ~= d then return "overload"
	elseif b == d then return "identical"
	else return "UNKNOWN"
	end
end

function getType(...)	
	if (select(1, ...)) ~= "__fullentities" then error("getStatus requires to work on __fullentities") end
	local d = get(...)
	if type(d) == "number" then return "number"
	elseif type(d) == "boolean" then return "boolean"
	elseif type(d) == "string" then return "string"
	elseif type(d) == "nil" then return "null"
	elseif type(d) == "table" then
		if d.__inline_fct then return "function"
		elseif d.__resolver then return "resolver"
		elseif d.__damage_type then return "damagetype"
		else return "table"
		end
	end
end
