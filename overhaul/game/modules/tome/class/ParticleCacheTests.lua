-- ToME4 Overhaul. GPL-3.0-or-later.
-- The isolated Archmage profile exercises real emitters with counted file reads.
local Particles = require "engine.Particles"
local path = "/data/gfx/particles/inferno.lua"

local function run()
	local env = getfenv(Particles.loaded)
	local reads, probes, images = 0, 0, 0
	local missing, reject = true, false
	local files = setmetatable({exists=function(file)
		if file == path then
			probes = probes + 1
			if missing then return false end
		end
		return fs.exists(file)
	end}, {__index=fs})
	local function read(file)
		if file == path then
			reads = reads + 1
			if reject then return nil, "test particle compile error" end
		elseif file == "/data/gfx/particles/image.lua" then
			images = images + 1
		end
		return loadfile(file)
	end
	local function check()
		-- Neither a missing definition nor a compile error may poison the path.
		local fallback = Particles.new("inferno")
		assert(fallback.def == "dummy" and reads == 0)
		fallback:dieDisplay()
		missing, reject = false, true
		local ok, err = pcall(Particles.new, "inferno")
		assert(not ok and tostring(err):find("test particle compile error", 1, true))
		reject = false
		local a = Particles.new("inferno", 1, {sub_particle="image", sub_particle_args={image="fire_particle", size=12}})
		local b = Particles.new("inferno")
		assert(reads == 2 and probes == 3 and images == 1)
		assert(a.subps and not b.subps and a.ps ~= b.ps and a.args ~= b.args)
		assert(a.args.can_shift and b.args.can_shift and not getmetatable(b.args))
		Particles:clearScriptCache("inferno")
		a.subps:dieDisplay()
		a:dieDisplay()
		a:checkDisplay()
		assert(reads == 3 and probes == 4 and images == 1 and a.subps.ps)
		Particles:clearScriptCache()
		a.subps:dieDisplay()
		a.subps:checkDisplay()
		assert(images == 2)
		a:dieDisplay()
		a.subps:dieDisplay()
		b:dieDisplay()
	end
	Particles:clearScriptCache()
	setfenv(Particles.loaded, setmetatable({fs=files, loadfile=read}, {__index=env}))
	local ok, err = xpcall(check, debug.traceback)
	setfenv(Particles.loaded, env)
	Particles:clearScriptCache()
	assert(ok, err)
	print("[OH TEST] particle script cache, sub-emitters and invalidation")
end

return {run=run}
