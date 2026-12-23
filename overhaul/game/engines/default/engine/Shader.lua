-- TE4 - T-Engine 4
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

require "engine.class"

--- Handles a particles system
-- Used by engine.Map
-- @classmod engine.Shader
module(..., package.seeall, class.make)

_M.verts = {}
_M.frags = {}
_M.progsperm = {}
_M.progs = {}
_M.progsreset = {}

-- Opt-in until a representative hardware run proves the extra material
-- switches are worthwhile. Only audited particle-only shaders are shared.
local shared_material_enabled = core.shader.materialCacheEnabled and core.shader.materialCacheEnabled() or false
-- Multiple Lua shader definitions may have the exact same source program
-- (fireflash/fireball); keep a separate material variant for their parameters.
local shared_families = {healing="healing", tentacles="tentacles", rotatingshield="rotatingshield",
    shockwave2="shockwave2", fireflash="fireball", fireball="fireball",
    spinningwinds="spinningwinds", spinningwinds2="spinningwinds",
    flames="sparks", sparks="sparks", stone="stone",
    lightningshield="lightningshield", circular_flames="circular_flames",
    flamehands="flamehands", flamewings="flamewings", awesomeaura="awesomeaura",
    crystalineaura="crystalineaura", shadow_simulacrum="shadow_simulacrum",
    sunaura="sunaura"}
-- Every bundled volumetric alias has the exact same 12 static uniform
-- fields and tick_start reset, and the same fragment source.
for _,name in ipairs({"bright_cylinder","conic_cylinder","dense_cylinder","fast_sphere",
        "ground_aura","horizontal_ellipsoid","no_idea_but_looks_cool","regular_cylinder",
        "sphere","thin_ground_aura","transparent_cylinder","vertical_and_awesome","volumetric"}) do
    shared_families["volumetric/"..name]="volumetric/volumetric"
end
local material_programs, material_variants = {}, {}

function _M:setParticleMaterialCache(enabled)
    if enabled ~= nil then shared_material_enabled = not not enabled end
    return shared_material_enabled
end

function _M:particleMaterialCacheStats()
    local p, m = 0, 0
    for _ in pairs(material_programs) do p = p + 1 end
    for _ in pairs(material_variants) do m = m + 1 end
    return p, m
end

loadNoDelay = true

function core.shader.allow(kind)
	return config.settings['shaders_kind_'..kind] and core.shader.active(4)
end

function _M:cleanup()
	local time = os.time()
	local todel = {}
    for key,v in pairs(material_variants) do
        if v.dieat < time then material_variants[key] = nil end
    end
	for name, s in pairs(self.progs) do
		if s.dieat < time then todel[name] = true end
	end
	for name, _ in pairs(todel) do
		self.progs[name] = nil
		self.progsreset[name] = nil
		print("Deleting temp shader", name)
	end
end

--- Make a shader
function _M:init(name, args, particle_material)
	self.args = args or {}
	self.name = name
	self.totalname = self:makeTotalName()
    self._particle_material = particle_material and shared_families[name] or nil
--	print("[SHADER] making shader from", name, " into ", self.totalname)

	if args and args.require_shader then
		if not core.shader.active(4) or not core.shader.active(args.require_shader) then return end
	end
	if args and args.require_kind then
		if not core.shader.active(4) or not core.shader.allow(args.require_kind) then return end
	end

	if not core.shader.active() then return end

	if not self.args.delay_load then
		self:loaded()
	else
		self.old_meta = getmetatable(self)
		setmetatable(self, {__index=function(t, k)
			if k ~= "shad" then return _M[k] end
			print("Shader delayed load running for", t.name)
			t:loaded()
			setmetatable(t, t.old_meta)
			t.old_meta = nil
			return t.shad
		end})
	end
end

function _M:makeTotalName(add)
	local str = {}
	local args = self.args
	if add then args = table.clone(add) table.merge(args, self.args) end
	for k, v in pairs(args) do
		if type(v) == "function" then v = v(self) end
		if type(v) == "number" then
			str[#str+1] = k.."="..tostring(v)
		elseif type(v) == "table" then
			if v.texture then
				if v.is3d then str[#str+1] = k.."=tex3d("..v.texture..")"
				else str[#str+1] = k.."=tex3d("..v.texture..")" end
			elseif #v == 2 then
				str[#str+1] = k.."=vec2("..v[1]..","..v[2]..")"
			elseif #v == 3 then
				str[#str+1] = k.."=vec3("..v[1]..","..v[2]..","..v[3]..")"
			elseif #v == 4 then
				str[#str+1] = k.."=vec4("..v[1]..","..v[2]..","..v[3]..","..v[4]..")"
			end
		end
	end
	table.sort(str)
	return self.name.."["..table.concat(str,",").."]"
end

--- Serialization
function _M:save()
	return class.save(self, {
		shad = true,
        _shared_material = true,
	})
end

function _M:getFragment(name)
	if not name then return nil end
	if self.frags[name] then return self.frags[name] end
	local f = fs.open("/data/gfx/shaders/"..name..".frag", "r")
	local code = {}
	while true do
		local l = f:read(1)
		if not l then break end
		code[#code+1] = l
	end
	f:close()
	-- if config.settings.cheat then
	-- 	print("====== FRAG")
	-- 	local nb = 1 for line in table.concat(code):gmatch("([^\n]*)\n") do print(nb, line) nb = nb + 1 end
	-- 	print("======")
	-- end
    local source=table.concat(code)
    if (name=="shockwave2" or name=="fireball") and core.particles and
        core.particles.fixtureCoordCacheEnabled and core.particles.fixtureCoordCacheEnabled() then
        source="#define TE4_PARTICLE_COORD_CACHE 1\n"..source
    end
	self.frags[name] = core.shader.newShader(source)
	print("[SHADER] created fragment shader from /data/gfx/shaders/"..name..".frag")
	return self.frags[name]
end

function _M:getVertex(name)
	if not name then return nil end
	if self.verts[name] then return self.verts[name] end
	local f = fs.open("/data/gfx/shaders/"..name..".vert", "r")
	local code = {}
	while true do
		local l = f:read(1)
		if not l then break end
		code[#code+1] = l
	end
	f:close()
	-- if config.settings.cheat then
	-- 	print("====== VERT")
	-- 	local nb = 1 for line in table.concat(code):gmatch("([^\n]*)\n") do print(nb, line) nb = nb + 1 end
	-- 	print("======")
	-- end
	self.verts[name] = core.shader.newShader(table.concat(code), true)
	print("[SHADER] created vertex shader from /data/gfx/shaders/"..name..".vert")
	return self.verts[name]
end

function _M:createProgram(def)
	local shad = core.shader.newProgram()
	if not shad then return nil end
	if def.vert then shad:attach(self:getVertex(def.vert)) end
	if def.frag then shad:attach(self:getFragment(def.frag)) end
	if not shad:compile() then return nil end
	return shad
end

-- A material variant is an immutable set of uniforms associated with one GL
-- program. Keep every emitter's own tick_start in a separate native clone.
-- Restrict sharing to the exact bundled shader signatures/sampler bindings.
function _M:loadParticleMaterial()
    if not (self._particle_material and shared_material_enabled and core.shader.materialStats) then return false end
    local variant = material_variants[self.totalname]
    if not variant then
        local f = loadfile("/data/gfx/shaders/"..self.name..".lua")
        if not f then return false end
        setfenv(f, setmetatable(table.clone(self.args), {__index=_G}))
        local def = f()
        if type(def) ~= "table" or def.frag ~= shared_families[self.name] or def.vert or def.permanent or
            def.require_shader or def.require_kind or type(def.args) ~= "table" then return false end
        local samplers = {}
        if (def.frag=="sparks" or def.frag=="lightningshield" or
            def.frag=="stone" or def.frag=="shadow_simulacrum") and not def.args.tex then
            def.args.tex={texture=0}
        end
        for k,v in pairs(def.args) do
            if type(v) == "table" and v.texture ~= nil then
                if type(v.texture) ~= "number" or v.is3d then return false end
                samplers[#samplers+1] = k.."="..v.texture
            elseif type(v) == "table" then
                if #v < 2 or #v > 4 then return false end
                for i=1,#v do if type(v[i]) ~= "number" then return false end end
            elseif type(v) ~= "number" then return false end
        end
        -- Include the complete sampler layout. These are actual sampler unit
        -- values, not textures, which remain bound independently at draw.
        table.sort(samplers)
        local key = def.frag..":"..table.concat(samplers,",")
        local root = material_programs[key]
        if not root then
            root = self:createProgram(def)
            if not root or not root.newMaterial then return false end
            for k,v in pairs(def.args) do
                if type(v)=="table" and v.texture~=nil then root:paramTexture(k,v.texture) end
            end
            material_programs[key] = root
        end
        local material = root:newMaterial()
        for k,v in pairs(def.args) do
            if type(v) == "number" then material:resetParamNumber(k,v)
            elseif v.texture~=nil then material:resetParamTexture(k,v.texture)
            else
                if #v==2 then material:resetParamNumber2(k,v[1],v[2])
                elseif #v==3 then material:resetParamNumber3(k,v[1],v[2],v[3])
                else material:resetParamNumber4(k,v[1],v[2],v[3],v[4]) end
            end
        end
        local num, oldest_key, oldest = 0, nil, math.huge
        for name,v in pairs(material_variants) do
            num=num+1
            if v.dieat < oldest then oldest_key,oldest=name,v.dieat end
        end
        if num>=256 then material_variants[oldest_key] = nil end
        variant = {material=material, resetargs=def.resetargs}
        material_variants[self.totalname] = variant
    end
    variant.dieat=os.time()+60*4
    self.shad = variant.material:clone()
    self._shared_material = true
    -- Different emitters can start on different frames. If this variant does
    -- not use a phase reset, write the same initial zero as its private GL
    -- program (the healing shader ignores it when circleDescendSpeed==0).
    local resets = variant.resetargs
    if resets and resets.tick_start then
        for k,v in pairs(resets) do self:setResetUniform(k,v(self)) end
    else
        self:setResetUniform("tick_start",0)
    end
    return true
end

function _M:loaded()
    if self:loadParticleMaterial() then return end
	if _M.progsperm[self.totalname] then
		-- print("[SHADER] using permcached shader "..self.totalname)
		self.shad = _M.progsperm[self.totalname]
	elseif _M.progs[self.totalname] then
		-- print("[SHADER] using cached shader "..self.totalname)
		self.shad = _M.progs[self.totalname].shad
		_M.progs[self.totalname].dieat = os.time() + 60*4
		if _M.progsreset[self.totalname] and self.shad then
			self.shad = self.shad:clone()
		end
	else
		print("[SHADER] Loading from /data/gfx/shaders/"..self.name..".lua")
		local f, err = loadfile("/data/gfx/shaders/"..self.name..".lua")
		if not f and err then
			if config.settings.cheat then
				error(err)
			else
				print("[SHADER] "..self.name.." not found, using fallback")
				f, err = loadfile("/data/gfx/shaders/fallback.lua")
			end
		end
		setfenv(f, setmetatable(self.args or {}, {__index=_G}))
		local def = f()

		if def.require_shader then
			if not core.shader.active(def.require_shader) then return end
		end
		if def.require_kind then
			if not core.shader.allow(def.require_kind) then return end
		end

		print("[SHADER] Loaded shader with totalname", self.totalname)

		if not _M.progs[self.totalname] then
			_M.progs[self.totalname] = {shad=self:createProgram(def), dieat=(os.time() + 60*4)}
		else
			_M.progs[self.totalname].dieat = (os.time() + 60*4)
		end

		if def.resetargs then
			_M.progsreset[self.totalname] = def.resetargs
		end

		self.shad = _M.progs[self.totalname].shad
		if self.shad then
			for k, v in pairs(def.args) do
				self:setUniform(k, v)
			end
		end

		if def.permanent then _M.progsperm[self.totalname] = self.shad end
	end

	if self.shad and _M.progsreset[self.totalname] then
		self.shad:resetClean()
		for k, v in pairs(_M.progsreset[self.totalname]) do
			self:setResetUniform(k, v(self))
		end
	end
end

function _M:setUniform(k, v)
    if self._shared_material then
        return self:setResetUniform(k,v)
    end
	if type(v) == "number" then
--		print("[SHADER] setting param", k, v)
		self.shad:paramNumber(k, v)
	elseif type(v) == "table" then
		if v.texture then
--			print("[SHADER] setting texture param", k, v.texture)
			self.shad:paramTexture(k, v.texture, v.is3d)
		elseif #v == 2 then
--			print("[SHADER] setting vec2 param", k, v[1], v[2])
			self.shad:paramNumber2(k, v[1], v[2])
		elseif #v == 3 then
--			print("[SHADER] setting vec3 param", k, v[1], v[2], v[3])
			self.shad:paramNumber3(k, v[1], v[2], v[3])
		elseif #v == 4 then
--			print("[SHADER] setting vec4 param", k, v[1], v[2], v[3], v[4])
			self.shad:paramNumber4(k, v[1], v[2], v[3], v[4])
		end
	end
end

function _M:setResetUniform(k, v)
	if type(v) == "number" then
		print("[SHADER] setting reset param", k, v)
		self.shad:resetParamNumber(k, v)
	elseif type(v) == "table" then
		if v.texture then
--			print("[SHADER] setting texture param", k, v.texture)
			self.shad:resetParamTexture(k, v.texture, v.is3d)
		elseif #v == 2 then
--			print("[SHADER] setting vec2 param", k, v[1], v[2])
			self.shad:resetParamNumber2(k, v[1], v[2])
		elseif #v == 3 then
--			print("[SHADER] setting vec3 param", k, v[1], v[2], v[3])
			self.shad:resetParamNumber3(k, v[1], v[2], v[3])
		elseif #v == 4 then
--			print("[SHADER] setting vec4 param", k, v[1], v[2], v[3], v[4])
			self.shad:resetParamNumber4(k, v[1], v[2], v[3], v[4])
		end
	end
end

----------------------------------------------------------------------------
-- Default shaders
----------------------------------------------------------------------------
default = {}

function _M:setDefault(kind, name, args)
	default[kind] = _M.new(name, args)
end
