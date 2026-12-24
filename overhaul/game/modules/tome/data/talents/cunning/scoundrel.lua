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

local Map = require "engine.Map"

newTalent{
	name = "Lacerating Strikes",
	type = {"cunning/scoundrel", 1},
	points = 5,
	require = cuns_req1,
	mode = "passive",
	no_break_stealth = true,
	getChance = function(self,t) return self:combatTalentLimit(t, 70, 25, 55) end, --Limit < 50%
	info = function(self,t)
		return require("mod.class.combat.CombatScaling").label(
			"Replace ordinary physical strikes with lacerating attacks that build bleed. Each turn deals 30% of the triggering physical hit before mitigation.",
			"将常规物理攻击替换为带流血标记的撕裂攻击。触发后每回合造成触发击减伤前物理伤害的 30%。")
	end,
}

newTalent{
	name = "Scoundrel's Strategies", short_name = "SCOUNDREL",
	type = {"cunning/scoundrel", 2},
	require = cuns_req2,
	mode = "passive",
	points = 5,
	getCritPenalty = function(self,t) return self:combatTalentLimit(t, 100, 25, 60) end,
	getDuration = function(self,t) return 4 end,
	getChance = function(self, t) return self:combatTalentLimit(t, 100, 12, 35) end, -- Limit < 100%
	disrupt = function(self,t,target)
		local used=self.turn_procs.scoundrel or {}
		if used[target] then return end
		local list={}
		for tid in table.stableScalarPairs(target.talents) do
			local talent=target:getTalentFromId(tid)
			if talent and not target.talents_cd[tid] and talent.mode=="activated" and not talent.innate then list[#list+1]=tid end
		end
		if #list==0 then return end
		local id=rng.table(list)
		target.talents_cd[id]=t.getDuration(self,t)
		self.turn_procs.scoundrel=used
		used[target]=true
	end,
	info = function(self,t)
		return require("mod.class.combat.CombatScaling").label(
			"Your basic physical attack builds distracting wounds. They reduce critical damage by %d%% for 5 turns and put a random talent on cooldown for %d turns, once per turn per enemy.",
			"常规物理攻击获得干扰伤口标记。触发后暴击伤害降低 %d%%，持续 5 回合，并使一个随机技能进入 %d 回合冷却。每个敌人每回合至多触发一次冷却。"):format(t.getCritPenalty(self,t),t.getDuration(self,t))
	end,
}

newTalent{
	name = "Misdirection",
	type = {"cunning/scoundrel", 3},
	mode = "passive",
	points = 5,
	require = cuns_req3,
	mode = "passive",
	getDuration = function(self, t) return self:combatTalentLimit(t, 100, 30, 55) end, --limit < 100%
	getChance = function(self, t) return self:combatTalentLimit(t, 50, 15, 35) end, --limit < 100%
	getDefense = function(self, t) return self:combatTalentStatDamage(t, "cun", 15, 60) end,
	passives = function(self, t, p)
		self:talentTemporaryValue(p, "combat_def", t.getDefense(self, t))
	end,
	callbackOnStatChange = function(self, t, stat, v)
		if stat == self.STAT_CUN then
			self:updateTalentPassives(t)
		end
	end,
	callbackOnTemporaryEffect = function(self, eff, eff_id, e, p)
		if e.status ~= "detrimental" or e.type ~= "physical" or not (p.src and p.src.__is_actor) then return end
		local chance = self:callTalent(self.T_MISDIRECTION, "getChance")
		if not rng.percent(chance) then return end
		game.logSeen(self, "#ORANGE#%s redirects the effect '%s'!#LAST#", self:getName():capitalize(), e.desc)
		
		local tgts = {}
		self:project({type="ball", radius=1}, self.x, self.y, function(px, py)
			local act = game.level.map(px, py, Map.ACTOR)
			if not act or self:reactionToward(act) >= 0 then return end
			tgts[#tgts+1] = act
		end)
		if #tgts > 0 then
			local target = rng.table(tgts)
			local newp = table.clone(p, false)
			newp.apply_power = self:combatAttack()
			target:setEffect(eff_id, newp.dur, newp)
		end
		
		return true
	end,
	info = function(self, t)
		return ([[Your abilities in sowing confusion and chaos have reached their peak.  Whenever a foe attempts to apply a detrimental physical effect to you, they have a %d%% chance to fail. If there is an adjacent enemy to you, you misdirect your foe into applying it to them at %d%% duration.
You gain %d defense.
The chance to apply status effects increases with your Accuracy and the Defense with your Cunning.]]):
		tformat(t.getChance(self,t),t.getDuration(self,t), t.getDefense(self, t))
	end,
}

newTalent{
	name = "Fumble",
	type = {"cunning/scoundrel", 4},
	require = cuns_req4,
	mode = "passive",
	points = 5,
	getDamage = function(self, t) return self:combatTalentStatDamage(t, "cun", 25, 400) end,
	getStacks = function(self,t) return math.floor(self:combatTalentLimit(t, 20, 5, 15)) end,
	callbackOnMeleeAttack = function(self, t, target, hitted, crit, weapon, damtype, mult, dam)
		if not (target and hitted and dam > 0) or self:reactionToward(target) >=0 then return nil end
		local dam = t.getDamage(self, t)
		local stacks = t.getStacks(self, t)
		target:setEffect(target.EFF_FUMBLE, 5, {power=3, max_power = stacks*3, dam=dam, stacks=1, max_stacks=stacks, src=self })
	end,
	callbackOnArcheryAttack = function(self, t, target, hitted, crit, weapon, ammo, damtype, mult, dam, talent)
		if not (target and hitted and dam > 0) or self:reactionToward(target) >=0 then return nil end
		local dam = t.getDamage(self, t)
		local stacks = t.getStacks(self, t)
		target:setEffect(target.EFF_FUMBLE, 5, {power=3, max_power = stacks*3, dam=dam, stacks=1, max_stacks=stacks, src=self })
	end,
	info = function(self, t)
		local stacks = t.getStacks(self, t)
		local dam = t.getDamage(self, t)
		return ([[Your melee and ranged attacks leave your foes unable to focus on any complex actions, giving them a stacking 3%% chance of failure the next time they try to use a talent (to a maximum of %d%%).
		If any effect causes the target's turn to fail they fumble and injure themself, taking %0.2f physical damage.
		If the turn loss was caused by this effect then Fumble is removed.
		The damage dealt increases with your Cunning.
		]]):tformat(stacks*3, damDesc(self, DamageType.PHYSICAL, dam))
	end,
}