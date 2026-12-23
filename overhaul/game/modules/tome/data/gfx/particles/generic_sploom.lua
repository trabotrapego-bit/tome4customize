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

local basenb = basenb or 200
local nb = 0
local radial = require "data.gfx.particles.oh_radial_packed"
local sradius
local function sample()
	local radius = radius
	if not sradius then sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2 end
	local x, y, a, r = radial.radiusFloat(0, sradius)
	local rf = r / sradius
	local density = math.cos(rf * math.pi / 2)
	local ndensity = math.sin(rf * math.pi / 2)
	
	local rate = 2

	return 3, 65 / math.abs(rate), 10, 0, 0,
		x, 0, 0, y, 0, 0, a, 0, 0, -1.5 * ndensity * rate * radius, 0.325 * density * rate * rate * radius, -0.0175 * density * rate * rate * rate * radius,
		rng.range(rm, rM)/255, -0.01, 0, rng.range(gm, gM)/255, -0.01, 0, rng.range(bm, bM)/255, -0.01, 0, rng.range(am, aM)/255 * density, 4/255 * density * rate, -0.14/255 * density * rate * rate
end
return radial.definition(sample),
function(self)
	if nb < 5 then
		self.ps:emit(radius*basenb)
		nb = nb + 1
		self.ps:emit(radius*basenb)
		nb = nb + 1
		self.ps:emit(radius*basenb)
		nb = nb + 1
		self.ps:emit(radius*basenb)
		nb = nb + 1
		self.ps:emit(radius*basenb)
		nb = nb + 1
	end
end,
5*radius*basenb, "particle_torus"
