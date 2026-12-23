-- ToME - Tales of Middle-Earth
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

local toggle = false

r = 50 g = 0 b = 70
if is_ascii then r = 32 g = 0 b = 64 end

-- Packed ABI and named fallback share identical sampling and field order.
local function sample()
	local ad = rng.range(0, 360)
	local a = math.rad(ad)
	local size = 12
	local halfSize = size / 2
	local p_size_2 = size
	local p_x_5 = rng.range(-engine.Map.tile_w * 0.4 - halfSize, engine.Map.tile_w * 0.4 - halfSize)
	local p_y_8 = rng.range(-engine.Map.tile_h * 0.4 - halfSize, engine.Map.tile_h * 0.4 - halfSize)
	local p_r_17 = r / 255
	local p_g_20 = g / 255
	local p_b_23 = b / 255
	local p_a_26 = rng.range(64, 120) / 255
	local p_av_27 = -1 / 255
	return 1, 35, p_size_2, 0.3, -0.05, p_x_5, 0, 0, p_y_8, 0, 0, 0, 0, 0, 0, 0, 0, p_r_17, 0, 0, p_g_20, 0, 0, p_b_23, 0, 0, p_a_26, p_av_27, 0
end

return { generator = function()
	local p_trail, p_life, p_size, p_sizev, p_sizea, p_x, p_xv, p_xa, p_y, p_yv, p_ya, p_dir, p_dirv, p_dira, p_vel, p_velv, p_vela, p_r, p_rv, p_ra, p_g, p_gv, p_ga, p_b, p_bv, p_ba, p_a, p_av, p_aa = sample()
	return { trail = p_trail, life = p_life, size = p_size, sizev = p_sizev, sizea = p_sizea, x = p_x, xv = p_xv, xa = p_xa, y = p_y, yv = p_yv, ya = p_ya, dir = p_dir, dirv = p_dirv, dira = p_dira, vel = p_vel, velv = p_velv, vela = p_vela, r = p_r, rv = p_rv, ra = p_ra, g = p_g, gv = p_gv, ga = p_ga, b = p_b, bv = p_bv, ba = p_ba, a = p_a, av = p_av, aa = p_aa }
end, generator_packed_v1 = sample, },
function(self)
	self.ps:emit(2)
end,
100
