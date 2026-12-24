-- TE4 - T-Engine 4 / ToME4 Overhaul
-- SPDX-License-Identifier: GPL-3.0-or-later
require "engine.class"

--- Gameplay identity of a map effect; distinct from the visual engine.MapEffect.
-- The native serializer registers class instances and restores each reference
-- to the same object. An atomic plain table is otherwise serialized by value,
-- splitting references held by talents, timed effects and particle emitters.
module(..., package.seeall, class.make)
