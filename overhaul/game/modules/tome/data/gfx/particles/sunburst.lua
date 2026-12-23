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

max_alpha = max_alpha or 120

local nb = 0
local radial = require "data.gfx.particles.oh_radial_packed"
local sradius
local function sample()
	local radius = radius
	if not sradius then sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2 end
	local x, y, a = radial.radiusFloat(sradius - 12, sradius)
	local static = rng.percent(40)

	return 1, 24, 3, static and 0.05 or 0.15, 0,
		x, 0, 0, y, 0, 0, static and a + math.rad(90 + rng.range(10, 20)) or a, 0, 0, static and 2 or 0.5 * (-1-nb) * radius / 2.7, 0, static and 0.01 or rng.float(-0.3, -0.2) * 0.3,
		rng.range(220, 255)/255, 0, 0, rng.range(200, 230)/255, 0, 0, 0, 0, 0, rng.range(25, max_alpha)/255, static and -0.034 or 0, 0.005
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
