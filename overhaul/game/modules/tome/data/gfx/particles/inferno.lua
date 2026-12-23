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
can_shift = true

local radial = require "data.gfx.particles.oh_radial_packed"
local function sample()
	local ad = rng.range(20+90, 160+90)
	local a, dir, ac, asi = radial.intAngle(ad)
	local r = rng.range(1, 20)
	local dirv = math.rad(rng.float(-1,1))
	local life = rng.range(10,30)

	return 1, life, rng.range(4, 12), -0.2, 0,
		r * ac, -0.1, 0, r * asi, -0.1, 0, dir, dirv, -dirv/life, rng.float(0.3, 1), 0, 0,
		rng.float(0.8, 1), 0, 0, rng.float(0.4, 0.7), 0, 0, rng.float(0, 1), 0, 0, rng.float(0.1, 0.3), 0, 0
end
return radial.definition(sample, core.particles.BLEND_SHINY),
function(self)
	self.ps:emit(4)
end,
40, "fire_particle"
