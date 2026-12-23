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

base_size = 32

local starts = {}
for i = 1, 4 do
	starts[#starts+1] = { a = math.rad(rng.range(0, 360)), r = rng.range(6, 20) }
end

-- Populate the beam based on the forks
for _, s in ipairs(starts) do
	s.x = 2 * math.cos(s.a)
	s.y = 2 * math.sin(s.a)
end
-- Packed ABI and named fallback share identical sampling and field order.
local function sample()
	local rad = rng.range(-3,3)
	local s = rng.table(starts)
	local ra = s.a
	local r = s.r
	local p_size_1 = rng.range(4, 6)
	local p_x_4 = s.x
	local p_y_7 = s.y
	local p_r_16 = 0xD7/255
	local p_g_19 = 0x8E/255
	local p_b_22 = 0x45/255
	local p_a_25 = rng.range(100, 220)/255
	return 0, 4, p_size_1, -0.1, 0, p_x_4, 0, 0, p_y_7, 0, 0, 0, 0, 0, 0, 0, 0, p_r_16, 0, 0, p_g_19, 0, 0, p_b_22, 0, 0, p_a_25, 0.05, 0
end

return { generator = function()
	local p_trail, p_life, p_size, p_sizev, p_sizea, p_x, p_xv, p_xa, p_y, p_yv, p_ya, p_dir, p_dirv, p_dira, p_vel, p_velv, p_vela, p_r, p_rv, p_ra, p_g, p_gv, p_ga, p_b, p_bv, p_ba, p_a, p_av, p_aa = sample()
	return { life = p_life, size = p_size, sizev = p_sizev, sizea = p_sizea, x = p_x, xv = p_xv, xa = p_xa, y = p_y, yv = p_yv, ya = p_ya, dir = p_dir, dirv = p_dirv, dira = p_dira, vel = p_vel, velv = p_velv, vela = p_vela, r = p_r, rv = p_rv, ra = p_ra, g = p_g, gv = p_gv, ga = p_ga, b = p_b, bv = p_bv, ba = p_ba, a = p_a, av = p_av, aa = p_aa }
end, generator_packed_v1 = sample, },
function(self)
	self.ps:emit(30 * 4)
end,
4*30*4
