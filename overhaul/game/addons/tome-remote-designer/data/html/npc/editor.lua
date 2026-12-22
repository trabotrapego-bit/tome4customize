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

local templates = {}
for file in fs.iterate("/data-remote-designer/html/templates/", function() return true end) do
	local fdata = fs.readAll("/data-remote-designer/html/templates/"..file)
	local name = 'hbs-'..file:sub(1, #file - 4)
	templates[#templates+1] = '<script id="'..name..'" class="hbs-template-source" type="text/x-handlebars-template">'..fdata..'</script>'
end

local data = [[
<!DOCTYPE html>
<html>
 
<head>
	<meta charset="utf-8">
	<title>NPC Designer</title>
	<link type="text/css" rel="stylesheet" media="all" href="/js/jquery-ui/jquery-ui.min.css" />
	<link type="text/css" rel="stylesheet" media="all" href="/js/jquery-ui/jquery-ui.theme.min.css" />
	<link type="text/css" rel="stylesheet" media="all" href="/css/darkui.css" />
	<link type="text/css" rel="stylesheet" media="all" href="/css/editor.css" />
	<link type="text/css" rel="stylesheet" media="all" href="/js/jquery.qtip.min.css" />
	<script src="/js/ace/ace.js" type="text/javascript" charset="utf-8"></script>
	<script type="text/javascript" src="/js/jquery-3.2.1.min.js"></script>
	<script type="text/javascript" src="/js/jquery.onmutate.min.js"></script>
	<script type="text/javascript" src="/js/jquery-ui/jquery-ui.min.js"></script>
	<script type="text/javascript" src="/js/jquery.qtip.min.js"></script>
	<script type="text/javascript" src="/js/handlebars-v4.0.11.js"></script>
	<script type="text/javascript" src="/js/fengari.js"></script>
	<script type="text/javascript" src="/class/LuaData.js"></script>
	<script type="text/javascript" src="/class/Editor.js"></script>
	<script type="text/javascript" src="/class/EntityEditor.js"></script>
	<script type="text/javascript" src="/class/NPC.js"></script>

	<link rel="stylesheet" href="/js/highlight/styles/monokai-sublime.css">
	<script src="/js/highlight/highlight.pack.js"></script>
</head>
 
<body class="darkui">

]]..table.concat(templates)..[[
<script type='text/te4-lua' id='LuaDataInit'>]]..fs.readAll('/data-remote-designer/html/class/LuaData.lua')..[[</script>

<div id='editor'></div>

<script type="text/javascript" src="/editor-lib.js"></script>
<script type="text/javascript" src="/npc/editor.js"></script>

</body>
 
</html>
]]

return data
