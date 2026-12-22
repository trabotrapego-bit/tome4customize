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
[[Physical effects can cause Off-balance (-15% damage). Magical effects can cause Spellshock (-20 all resistances). Mental effects can cause Brainlock (one skill on cooldown, half cooldown recovery).]],
[[物理异常可附加失去平衡，造成伤害降低 15%。魔法异常可附加法术冲击，全抗降低 20 个百分点。精神异常可附加思维封锁，随机一个技能进入冷却，冷却恢复速度减半。]])
