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

local life = life or 30
local density = density or 266
bx = x or 0
by = y or 0
local nb = 0
local radial = require "data.gfx.particles.oh_radial_packed"
local sradius
local function sample()
	local radius = radius
	if not sradius then sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2 end
	local x, y, a = radial.radiusFloat(0, sradius / 2)
	local bx = math.floor(x / engine.Map.tile_w)
	local by = math.floor(y / engine.Map.tile_h)
	local static = rng.percent(40)
	local s = 3
	if size then
		s = rng.range(size[1], size[2])
	end

	return 1, life, s, 0, 0,
		bx + x, 0, 0, by + y, 0, 0, a, 0, 0, sradius / 2 / life, 0, 0,
		rng.range(rm or 255, rM or 255)/255, 0, 0, rng.range(gm or 255, gM or 255)/255, 0, 0, rng.range(bm or 255, bM or 255)/255, 0, 0, rng.range(am or 255, aM or 255)/255, 0.01, 0
end
return radial.definition(sample),
function(self)
	if nb < 5 then
		self.ps:emit(radius*density)
		nb = nb + 1
		self.ps:emit(radius*density)
		nb = nb + 1
		self.ps:emit(radius*density)
		nb = nb + 1
		self.ps:emit(radius*density)
		nb = nb + 1
		self.ps:emit(radius*density)
		nb = nb + 1
	end
end,
5*radius*density, img or nil
