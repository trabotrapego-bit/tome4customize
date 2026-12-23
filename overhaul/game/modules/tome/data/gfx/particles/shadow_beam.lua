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
local widebeam = widebeam and true or false

local nbp = 0
local points = {}

local function make_beam(fork_i)
	local c = rng.range(20, 80)/255
	local a = 1 or rng.float(0.7, 0.9)
	local size = fork_i == 1 and 1 or 1
	local starta = basedir+math.pi/2
	local starts = rng.range(-0, 0)
	points[#points+1] = {c=c, a=a, size=size * (widebeam and 2 or 1), x=cos_side * starts, y=sin_side * starts, prev=-1}

	local nb = widebeam and 6 or 3
	local segment = basesize / nb
	for i = 0, nb - 1 do
		-- Split point in the segment
		local split = rng.range(0, segment) + i * segment
		local dev = (rng.range(-4, 4) * (9 + fork_i) / 10) * (widebeam and 3 or 1)
		points[#points+1] = {
			c=c, a=a, 
			movea=basedir+dev+math.pi/2, 
			size=(size + rng.range(-2, 2)) * (widebeam and 2 or 1), 
			x=cos_base * split + cos_side * dev,
			y=sin_base * split + sin_side * dev,
			prev=#points-1
		}
	end

	points[#points+1] = {c=c, a=a, size=size * (widebeam and 2 or 1), x=tx, y=ty, prev=#points-1}
	nbp = #points
end

for fork_i = 1, widebeam and 60 or 20 do make_beam(fork_i) end

local last_id = -1

-- Consume each point in O(1), keeping the original trail identifiers.
local next_point = 1
-- Populate the lightning based on the forks
-- ABI v1: the same independent sample feeds both the packed and named callbacks.
local function sample(id)
	local p = points[next_point]
	points[next_point] = nil
	next_point = next_point + 1

	local trail = (p.prev == -1) and -1 or last_id
	local vel = rng.float(-1, 1)
	last_id = id
	return
		trail, 6, p.size, 0, 0,
		p.x, 0, 0, p.y, 0,
		0, p.movea, 0, 0, vel,
		0, 0, p.c, 0, 0,
		p.c, 0, 0, p.c, 0,
		0, 0.8, 0, 0.001
end

return { engine=core.particles.ENGINE_LINES, generator = function(id)
		local p_trail, p_life, p_size, p_sizev, p_sizea, p_x, p_xv, p_xa, p_y, p_yv,
			p_ya, p_dir, p_dirv, p_dira, p_vel, p_velv, p_vela, p_r, p_rv, p_ra,
			p_g, p_gv, p_ga, p_b, p_bv, p_ba, p_a, p_av, p_aa = sample(id)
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
		self.ps:emit(widebeam and 60 or 10)
		nbp = nbp - (widebeam and 60 or 10)
	end
end,
nbp, "particles_images/beam"
