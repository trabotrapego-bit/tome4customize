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

can_shift = true
-- Keep sampling order identical for both interfaces (including the
-- historical unused percent roll) so particle RNG consumption is unchanged.
local function sample()
	local radius = 0
	local sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2
	local ad = rng.float(0, 360)
	local a = math.rad(ad)
	local r = rng.float(0, sradius / 4)
	local x = r * math.cos(a)
	local y = r * math.sin(a)
	local bx = math.floor(x / engine.Map.tile_w)
	local by = math.floor(y / engine.Map.tile_h)
	local static = rng.percent(40)
	local red = rng.range(220, 255)/255
	local green = rng.range(200, 230)/255
	local alpha = rng.range(25, 220)/255
	return x, y, a, sradius / 2 / 6, red, green, alpha
end

return {
	generator = function()
		local x, y, a, vel, red, green, alpha = sample()
		return {
			trail = 1, life = 6, size = 3, sizev = 0, sizea = 0,
			x = x, xv = 0, xa = 0, y = y, yv = 0, ya = 0,
			dir = a, dirv = 0, dira = 0, vel = vel, velv = 0, vela = 0,
			r = red, rv = 0, ra = 0, g = green, gv = 0, ga = 0,
			b = 0, bv = 0, ba = 0, a = alpha, av = 0, aa = 0,
		}
	end,
	-- ABI: trail/life; size; x/y; direction/velocity; RGBA, each with derivatives.
	generator_packed_v1 = function()
		local x, y, a, vel, red, green, alpha = sample()
		return 1, 6, 3, 0, 0, x, 0, 0, y, 0, 0, a, 0, 0, vel, 0, 0,
			red, 0, 0, green, 0, 0, 0, 0, 0, alpha, 0, 0
	end,
},
function(self)
	self.ps:emit(30)
end,
30*6
