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

local radius = radius or 5
base_size = 32
can_shift = true

local radial = require "data.gfx.particles.oh_radial_packed"
local function sample()
	local ad = rng.range(0, 360)
	local a, dir, ac, asi = radial.intAngle(ad)
	local r = rng.avg(1, 16 + 32 * radius)
	local dirv = math.rad(5)

	return 1, 50, rng.range(3, 6), -0.1, 0,
		r * ac, 0, 0, r * asi, 0, 0, dir, dirv, 0, 5, 0, 0,
		rng.range(180, 220)/255, 0, 0, rng.range(0, 0)/255, 0, 0, rng.range(200, 255)/255, 0, 0, rng.range(80, 220)/255, 0, 0
end
return radial.definition(sample),
function(self)
	self.ps:emit(radius * radius / 2)
end,
2000,
"weather/snowflake"
