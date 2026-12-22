-----------------------------------------------------------------------------
-- Xavante File handler
--
-- Authors: Javier Guerra and Andre Carregal
-- Copyright (c) 2004-2007 Kepler Project
--
-- $Id: luahandler.lua,v 1.26 2009/08/11 01:48:07 mascarenhas Exp $
----------------------------------------------------------------------------

local url = require "socket.url"
local mime = require "xavante.mime"
local enc = require "xavante.encoding"
local xavante = require "xavante"
local httpd = require "xavante.httpd"
local json = require "mod.class.remotedesigner.json"

xavante.mimetypes = xavante.mimetypes or {}
xavante.encodings = xavante.encodings or {}

local function fcthandler (req, res, fct)
	local data, ctype = fct(req, res)

	if type(data) == "table" then data = json.encode(data) end

	res.headers["Content-Type"] = ctype or "text/html"
	res.headers["Content-Length"] = #data
	res:send_data(data)
	return res
end

local function filehandler (req, res, baseDir)
	local data, ctype = "", nil
	local file = baseDir .."/".. req.relpath
	local fct, err = loadfile(file)

	if not fct then
		data = tostring(err)
	else
		local ok
		ok, data, ctype = pcall(fct, req, res)
		if not ok then
			ctype = "text/html"
		end
	end

	if type(data) == "table" then data = json.encode(data) end

	res.headers["Content-Type"] = ctype or "text/html"
	res.headers["Content-Length"] = #data
	res:send_data(data)
	return res
end

return function (fct)
	if type(fct) == "table" then
		return function (req, res)
			return filehandler (req, res, fct.baseDir)
		end
	else
		return function (req, res)
			return fcthandler (req, res, fct)
		end
	end
end

