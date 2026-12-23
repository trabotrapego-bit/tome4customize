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

local nb = 12
local dir = 0
local spread = spread or 55/2
local radius = radius or 6

dir = math.deg(math.atan2(ty, tx))

-- Radius is fixed when the worker creates this emitter; nb changes only after emit.
local geometry = _G.__te4_beam_geometry_v1
if not geometry then
	geometry = assert(loadfile("/engine/ParticleBeamGeometry.lua"))()
	_G.__te4_beam_geometry_v1 = geometry
end
local frame = geometry.breath(radius, engine.Map.tile_w, engine.Map.tile_h)
local min_dir, max_dir = dir - spread, dir + spread
local vel_min, vel_max, size = frame(nb)

-- ABI v1: the same independent sample feeds both the packed and named callbacks.
local function sample()
	local ad = rng.float(min_dir, max_dir)
	local a = math.rad(ad)
	local r = 0
	local x = r * math.cos(a)
	local y = r * math.sin(a)
	local static = rng.percent(40)

	return
		1, 12, size, 0, 0,
		x, 0, 0, y, 0,
		0, a, 0, 0, rng.float(vel_min, vel_max),
		0, 0, rng.range(200, 230)/255, 0, 0,
		rng.range(130, 160)/255, 0.005, 0.0005, rng.range(50, 70)/255, 0,
		0, rng.range(255, 255)/255, static and -0.034 or 0, 0.005
end

return { generator = function()
		local p_trail, p_life, p_size, p_sizev, p_sizea, p_x, p_xv, p_xa, p_y, p_yv,
			p_ya, p_dir, p_dirv, p_dira, p_vel, p_velv, p_vela, p_r, p_rv, p_ra,
			p_g, p_gv, p_ga, p_b, p_bv, p_ba, p_a, p_av, p_aa = sample()
		return {
			trail = p_trail, life = p_life, size = p_size, sizev = p_sizev, sizea = p_sizea,
			x = p_x, xv = p_xv, xa = p_xa, y = p_y, yv = p_yv,
			ya = p_ya, dir = p_dir, dirv = p_dirv, dira = p_dira, vel = p_vel,
			velv = p_velv, vela = p_vela, r = p_r, rv = p_rv, ra = p_ra,
			g = p_g, gv = p_gv, ga = p_ga, b = p_b, bv = p_bv,
			ba = p_ba, a = p_a, av = p_av, aa = p_aa,
		}
	end,
	generator_packed_v1 = sample,
},
function(self)
	if nb > 0 then
		local i = math.min(nb, 6)
		i = (i * i) * radius
		self.ps:emit(i)
		nb = nb - 1
		vel_min, vel_max, size = frame(nb)
	end
end,
30*radius*7*12,
"particle_cloud"
