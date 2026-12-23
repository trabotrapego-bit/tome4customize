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

local nb = 0
local radial = require "data.gfx.particles.oh_radial_packed"
local sradius
local function sample()
	local radius = radius
	if not sradius then sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2 end
	local x, y, a = radial.radiusFloat(0, sradius / 2)
	local static = rng.percent(40)

	return 1, 10, 3, 0, 0,
		x, 0, 0, y, 0, 0, a, 0, 0, sradius / 2 / 10, 0, 0,
		rng.range(200, 230)/255, 0, 0, rng.range(130, 160)/255, 0.005, 0.0005, rng.range(50, 70)/255, 0, 0, rng.range(255, 255)/255, static and -0.034 or 0, 0.005
end
return radial.definition(sample),
function(self)
	if nb < 5 then
		self.ps:emit(radius*266)
		nb = nb + 1
		self.ps:emit(radius*266)
		nb = nb + 1
		self.ps:emit(radius*266)
		nb = nb + 1
		self.ps:emit(radius*266)
		nb = nb + 1
		self.ps:emit(radius*266)
		nb = nb + 1
	end
end,
5*radius*266
