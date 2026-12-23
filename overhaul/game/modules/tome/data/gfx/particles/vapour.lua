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
	local ad = rng.range(0, 360)
	local a, dir, ac, asi = radial.intAngle(ad)
	local r = rng.range(1, 20)
	local dirv = math.rad(1)

	return 1, 10, 1, 0.5, 0,
		r * ac, -0.1, 0, r * asi, -0.1, 0, radial.intRad(rng.range(0, 360)), 0, 0, 0.1, 0, 0,
		rng.range(0, 20)/255, 0, 0, rng.range(220, 255)/255, 0.005, 0.0005, rng.range(100, 170)/255, 0, 0, rng.range(25, 220)/255, 0, 0.005
end
return radial.definition(sample),
function(self)
	self.ps:emit(4)
end,
40,
"particle_torus"
