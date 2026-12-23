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
local forks = {{}, {}}
local m1 = forks[1]
local m2 = forks[2]
local tiles = math.ceil(math.sqrt(tx*tx+ty*ty))
local tx = tx * engine.Map.tile_w
local ty = ty * engine.Map.tile_h
local breakdir = math.rad(rng.range(-8, 8))
m1.bx = 0
m1.by = 0
m1.thick = 5
m1.dir = math.atan2(ty, tx) + breakdir
m1.size = math.sqrt(tx*tx+ty*ty) / 2

m2.bx = m1.size * math.cos(m1.dir)
m2.by = m1.size * math.sin(m1.dir)
m2.thick = 5
m2.dir = math.atan2(ty, tx) - breakdir
m2.size = math.sqrt(tx*tx+ty*ty) / 2
	m1.cos_dir, m1.sin_dir = math.cos(m1.dir), math.sin(m1.dir)
	m2.cos_dir, m2.sin_dir = math.cos(m2.dir), math.sin(m2.dir)

-- Add more forks
for i = 1, math.min(math.max(3, m1.size / 5), 20) do
	local m = rng.percent(50) and forks[1] or forks[2]
	if rng.percent(60) then m = rng.table(forks) end
	local f = {}
	f.thick = 2
	f.dir = m.dir + math.rad(rng.range(-30,30))
		f.cos_dir, f.sin_dir = math.cos(f.dir), math.sin(f.dir)
	f.size = rng.range(6, 25)
	local br = rng.range(1, m.size)
	f.bx = br * m.cos_dir + m.bx
	f.by = br * m.sin_dir + m.by
	forks[#forks+1] = f
end

local cos_rad, sin_rad = {}, {}
for i = -3, 3 do
	local a = math.rad(i)
	cos_rad[i], sin_rad[i] = math.cos(a), math.sin(a)
end
-- Populate the lightning based on the forks
-- ABI v1: the same independent sample feeds both the packed and named callbacks.
local function sample()
	local f = rng.table(forks)
	local a = f.dir
	local rad = rng.range(-3,3)

	local r = rng.range(1, f.size)

	return
		0, life or 4, f.thick, 0, 0,
		r * f.cos_dir + 3 * cos_rad[rad] + f.bx, 0, 0, r * f.sin_dir + 3 * sin_rad[rad] + f.by, 0,
		0, 0, 0, 0, 0,
		0, 0, rng.range(140, 200)/255, 0, 0,
		rng.range(180, 220)/255, 0, 0, rng.range(220, 240)/255, 0,
		0, rng.range(230, 255)/255, 0, 0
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
	self.nb = (self.nb or 0) + 1
	if self.nb < 4 then
		self.ps:emit(230*tiles)
	end
end,
4*(nb_particles or 230)*tiles
