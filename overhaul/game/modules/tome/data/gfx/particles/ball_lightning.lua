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

local nb = 12
local dir
local radius = radius or 6

local radial = require "data.gfx.particles.oh_radial_packed"
local speeds
local function sample()
	if not speeds then
		local sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2
		speeds = radial.originVelocityCurve(sradius, 12)
	end
	local x, y, a = radial.originFloat(0, 360)
	local static = rng.percent(40)
	local vel = speeds[nb]

	return 1, 12, radial.originSizes[nb], 0, 0,
		x, 0, 0, y, 0, 0, a, 0, 0, rng.float(vel * 0.6, vel * 1.2), 0, 0,
		rng.range(140, 200)/255, 0, 0, rng.range(180, 220)/255, 0, 0, rng.range(220, 240)/255, 0, 0, rng.range(230, 255)/255, 0, 0
end
return radial.definition(sample),
function(self)
	if nb > 0 then
		local i = math.min(nb, 6)
		i = (i * i) * radius
		self.ps:emit(i)
		nb = nb - 1
	end
end,
30*radius*7*12,
"particle_cloud"
