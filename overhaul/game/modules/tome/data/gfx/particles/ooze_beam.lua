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

-- Make the 2 main forks
local tx = tx * engine.Map.tile_w
local ty = ty * engine.Map.tile_h
local basesize = math.sqrt((ty*ty)+(tx*tx))
local basedir = math.atan2(ty, tx)
local cos_base, sin_base = math.cos(basedir), math.sin(basedir)
local cos_side, sin_side = math.cos(basedir+math.pi/2), math.sin(basedir+math.pi/2)

local points = {}

for fork_i = 1, 10 do
	local bc = fork_i == 1 and 0 or rng.float(0.8, 1)
	local c = 0.5
	local a = 1 or rng.float(0.3, 0.6)
	local size = fork_i == 1 and 8 or 0.5
	local starta = basedir+math.pi/2
	local starts = rng.range(-12, 12)
	points[#points+1] = {bc=bc, c=c, a=a, size=size, x=cos_side * starts, y=sin_side * starts, prev=-1}

	local nb = fork_i == 1 and 2 or 6
	local segment = basesize / nb
	for i = 0, nb - 1 do
		-- Split point in the segment
		local split = rng.range(0, segment) + i * segment
--[[	
		local dev = math.rad(rng.range(-8, 8))
		points[#points+1] = {
			bc=bc, c=c, a=a, 
			movea=basedir+dev+math.pi/2, 
			size=size + rng.range(-2, 2), 
			x=math.cos(basedir+dev) * split, 
			y=math.sin(basedir+dev) * split, 
			prev=#points-1
		}
--]]
-- [[
		local dev = rng.range(-8, 8) * (9 + fork_i) / 10
		points[#points+1] = {
			bc=bc, c=c, a=a, 
			movea=basedir+dev+math.pi/2, 
			size=size + rng.range(-2, 2), 
			x=cos_base * split + cos_side * dev,
			y=sin_base * split + sin_side * dev,
			prev=#points-1
		}
--]]
	end

	points[#points+1] = {bc=bc, c=c, a=a, size=size, x=tx, y=ty, prev=#points-1}
end
local nbp = #points

-- Consume each point in O(1), keeping the original trail identifiers.
local next_point = 1
-- Populate the lightning based on the forks
-- ABI v1: the same independent sample feeds both the packed and named callbacks.
local function sample()
	local p = points[next_point]
	points[next_point] = nil
	next_point = next_point + 1

	return
		p.prev, 12, p.size, 0, 0,
		p.x, 0, 0, p.y, 0,
		0, p.movea, 0, 0, rng.float(-1, 1),
		0, 0, p.bc / 5, 0, 0,
		p.c, 0, 0, p.bc / 5, 0,
		0, p.a, 0, -0.04
end

return { blend_mode=core.particles.BLEND_SHINY, engine=core.particles.ENGINE_LINES, generator = function()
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
	if nbp > 0 then
		self.ps:emit(10)
		nbp = nbp - 10
	end
end,
nbp, "particles_images/beam"
