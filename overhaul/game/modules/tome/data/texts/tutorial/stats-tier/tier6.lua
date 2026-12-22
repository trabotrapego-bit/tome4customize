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

return require("mod.class.combat.CombatScaling").label(
[[For eligible effects, each full 50 percentage points above 100% on one hit after immunity adds one cross-tier turn. Two hits of 75% grant none. One hit of 150% grants one turn and 200% grants two.]],
[[允许跨阶的异常只看扣除免疫后的单次附着量。超过 100% 的部分每满 50 个百分点，附加 1 回合跨阶效果。两次 75% 不跨阶，单次 150% 为 1 回合，200% 为 2 回合。]])
