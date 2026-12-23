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

-- Make the ray
local geometry = _G.__te4_beam_geometry_v1
if not geometry then
	geometry = assert(loadfile("/engine/ParticleBeamGeometry.lua"))()
	_G.__te4_beam_geometry_v1 = geometry
end
local tiles, ray_dir, ray_size, cos_a, sin_a, minus_cos, minus_sin, plus_cos, plus_sin =
	geometry.ray(tx, ty, engine.Map.tile_w, engine.Map.tile_h, true)
local rr_limit = engine.Map.tile_w * 0.50
local ray_limit = ray_size - 32
local nb = rng.range(0, 360)

-- Populate the beam based on the forks
-- ABI v1: the same independent sample feeds both the packed and named callbacks.
local function sample()
	local r = rng.range(1, ray_limit)

	local side = rng.chance(2)
	local rr = rng.float(2, rr_limit)

	local vel = rng.float(1.2, 6)

	return
		0, 32 / vel, rng.float(2, 5), -0.1, 0,
		r * cos_a + rr * (side and minus_cos or plus_cos), 0, 0, r * sin_a + rr * (side and minus_sin or plus_sin), 0,
		0, ray_dir, 0, 0, vel,
		-0.1, 0.01, rng.range(120, 255)/255, 0, 0,
		rng.range(120, 200)/255, 0.005, 0.0005, rng.range(0, 10)/255, 0,
		0, rng.range(25, 220)/255, static and -0.034 or 0, 0.005
end

return { generator = function()
		local p_trail, p_life, p_size, p_sizev, p_sizea, p_x, p_xv, p_xa, p_y, p_yv,
			p_ya, p_dir, p_dirv, p_dira, p_vel, p_velv, p_vela, p_r, p_rv, p_ra,
			p_g, p_gv, p_ga, p_b, p_bv, p_ba, p_a, p_av, p_aa = sample()
		return {
			life = p_life, size = p_size, sizev = p_sizev, sizea = p_sizea, x = p_x,
			xv = p_xv, xa = p_xa, y = p_y, yv = p_yv, ya = p_ya,
			dir = p_dir, dirv = p_dirv, dira = p_dira, vel = p_vel, velv = p_velv,
			vela = p_vela, r = p_r, rv = p_rv, ra = p_ra, g = p_g,
			gv = p_gv, ga = p_ga, b = p_b, bv = p_bv, ba = p_ba,
			a = p_a, av = p_av, aa = p_aa,
		}
	end,
	generator_packed_v1 = sample,
},
function(self)
	nb = nb + 2
	self.ps:emit(2*tiles*(geometry.phaseCos(nb) + 1.7))
	if nb >= 360 then nb = nb - 360 end
end,
32*9*tiles,
"particle_cloud",
true -- stay forever
