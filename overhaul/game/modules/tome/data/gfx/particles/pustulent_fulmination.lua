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

--------------------------------------------------------------------------------------
-- Advanced shaders
--------------------------------------------------------------------------------------
if core.shader.active(4) then
use_shader = {type="fireflash"}
base_size = 64

local nb = 0

local dir = 0
if proj_x and src_x then
	dir = math.deg(math.atan2(proj_y-src_y, proj_x-src_x))
end

return {
	system_rotation = dir, system_rotationv = 0,
	generator = function()
	return {
		life = 42,
		--size = 30, sizev = 2.1*64*radius/16, sizea = 0,
		size = 3.5*64*radius, sizev = 0, sizea = 0,

		x = 0, xv = 0, xa = 0,
		y = 0, yv = 0, ya = 0,
		dir = 0, dirv = dirv, dira = 0,
		vel = 0, velv = 0, vela = 0,

		r = 1, rv = 0, ra = 0,
		g = 1, gv = 0, ga = 0,
		b = 1, bv = 0, ba = 0,
		a = 1, av = 0, aa = 0,
	}
end, },
function(self)
	if nb < 1 then
		self.ps:emit(1)
	end
	nb = nb + 1
end,
1, "particles_images/putrescent_pustules_fireflash"


--------------------------------------------------------------------------------------
-- Default
--------------------------------------------------------------------------------------
else
local nb = 0
local radial = require "data.gfx.particles.oh_radial_packed"
local sradius
local function sample()
	local radius = radius
	if not sradius then sradius = (radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2 end
	local x, y, a = radial.radiusFloat(sradius - 5, sradius)
	local static = rng.percent(40)

	return 1, 24, 3, static and 0.05 or 0.15, 0,
		x, 0, 0, y, 0, 0, static and a + math.rad(90 - rng.range(10, 20)) or a, 0, 0, static and -2 or 0.5 * (-1-nb) * radius / 2.7, 0, static and -0.01 or rng.float(-0.3, -0.2) * 0.3,
		rng.range(0, 10)/255, 0, 0, rng.range(200, 255)/255, 0, 0, rng.range(120, 170)/255, 0, 0, rng.range(25, 220)/255, static and -0.034 or 0, 0.005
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

end
