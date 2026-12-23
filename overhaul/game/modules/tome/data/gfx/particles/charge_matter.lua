-- ToME - Tales of Middle-Earth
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

-- A single cached factory handles the common trajectory; palette stays per effect.
local key = "tome.particles.v13_bolt_trail_geometry"
local family = package.loaded[key]
if not family then
    family = assert(loadfile("/data/gfx/particles/_v13_bolt_trail_geometry.lua"))()
    package.loaded[key] = family
end
local function palette(static)
	local p_r_0 = rng.range(255, 255)/255
	local p_g_3 = rng.range(180, 255)/255
	local p_b_6 = rng.range(180, 255)/255
	local p_a_9 = rng.range(200, 255)/255
	local p_av_10 = static and -0.034 or 0
	return p_r_0, 0.005, 0.0005, p_g_3, 0.005, 0.0005, p_b_6, 0.005, 0.0005, p_a_9, p_av_10, 0.005
end

return family.make(engine.Map.tile_w, engine.Map.tile_h, "trail", palette, false),
function(self)
	if nb < 1 then
		self.ps:emit(40)
	end
	nb = nb + 1
end,
40
