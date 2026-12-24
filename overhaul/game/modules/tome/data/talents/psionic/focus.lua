-- ToME - Tales of Maj'Eyal
-- Copyright (C) 2009, 2010, 2011, 2012, 2013 Nicolas Casalini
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

newTalent{
	name = "Mindlash",
	type = {"psionic/focus", 1},
	require = psi_wil_req1,
	points = 5,
	random_ego = "attack",
	cooldown = 3,
	psi = 10,
	tactical = { ATTACKAREA = { PHYSICAL = 2} },
	range = function(self,t) return math.floor(self:combatTalentScale(t, 4, 6)) end,
	getDamage = function (self, t)
		return self:combatTalentMindDamage(t, 10, 240)
	end,
	requires_target = true,
	target = function(self, t)
		return {type="beam", range=self:getTalentRange(t), talent=t}
	end,
	action = function(self, t)
		local tg = self:getTalentTarget(t)
		local x, y = self:getTarget(tg)
		if not x or not y then return nil end
		local dam = self:mindCrit(t.getDamage(self, t))
		
		self:project(tg, x, y, function(px, py)
			DamageType:get(DamageType.KINETIC_BEAM).projector(self,px,py,DamageType.KINETIC_BEAM,dam,{oh_talent=t})
		end, {type="mindsear"})
		game:playSoundNear(self, "talents/spell_generic")
		
		return true
	end,
	info = function(self, t)
		local dam = t.getDamage(self, t)
		return require("mod.class.combat.CombatScaling").label(
			"Deal %d physical damage in a beam. Mindpower opposes Physical Save. A hit reaching 150%% buildup inflicts Off-balance for 1 turn, or 2 turns at 200%%. The target deals 15%% less damage while Off-balance.",
			"射线造成 %d 物理伤害。精神强度对抗物理豁免。单次附着达到 150%% 时，目标失去平衡 1 回合，达到 200%% 时持续 2 回合。失去平衡期间，目标造成的伤害降低 15%%。"):format(damDesc(self, DamageType.PHYSICAL, dam))
	end,
}

newTalent{
	name = "Pyrokinesis",
	type = {"psionic/focus", 1},
	require = psi_wil_req2,
	points = 5,
	random_ego = "attack",
	cooldown = 15,
	psi = 20,
	tactical = { ATTACK = { FIRE = 2 } },
	range = 0,
	requires_target = true,
	radius = function(self,t) return math.floor(self:combatTalentScale(t, 4, 6)) end,
	getDamage = function (self, t)
		return self:combatTalentMindDamage(t, 20, 450)
	end,
	target = function(self, t)
		return {type="ball", range=self:getTalentRange(t), radius=self:getTalentRadius(t), friendlyfire=false}
	end,
	action = function(self, t)
		local dam = self:mindCrit(t.getDamage(self, t))
		local tg = self:getTalentTarget(t)
		if self:hasEffect(self.EFF_TRANSCENDENT_PYROKINESIS) then
			self:project(tg, self.x, self.y, DamageType.FLAMESHOCK, {dur=6, dam=dam, apply_power=self:combatMindpower()})
		else
			self:project(tg, self.x, self.y, DamageType.FIREBURN, {dur=6, initial=0, dam=dam})
		end
		game.level.map:particleEmitter(self.x, self.y, tg.radius, "fireflash", {radius=tg.radius})
		return true
	end,
	info = function(self, t)
		local radius = self:getTalentRadius(t)
		local dam = t.getDamage(self, t)
		return ([[Telekinetically energize the matter of all foes within %d squares at the molecular level, setting them ablaze. This does %0.1f fire damage over six turns.]]):
		tformat(radius, damDesc(self, DamageType.FIRE, dam))
	end,
}

newTalent{
	name = "Brain Storm",
	type = {"psionic/focus", 1},
	points = 5, 
	require = psi_wil_req3,
	psi = 15,
	cooldown = 10,
	range = function(self,t) return math.floor(self:combatTalentScale(t, 3, 5)) end,
	radius = function(self,t) return math.floor(self:combatTalentScale(t, 2, 3)) end,
	tactical = { DISABLE = 1, ATTACKAREA = { LIGHTNING = 2 } },
	requires_target=true,
	target = function(self, t) return {type="ball", range=self:getTalentRange(t), selffire=false, radius=self:getTalentRadius(t), talent=t} end,
	getDamage = function(self, t) return self:combatTalentMindDamage(t, 20, 290) end,
	action = function(self, t)		
		local tg = self:getTalentTarget(t)
		local x, y = self:getTarget(tg)
		if not x or not y then return nil end
		
		local dam=t.getDamage(self, t)
		
		self:project(tg, x, y, DamageType.BRAINSTORM, self:mindCrit(dam))
		
		-- Lightning ball gets a special treatment to make it look neat
		local sradius = (tg.radius + 0.5) * (engine.Map.tile_w + engine.Map.tile_h) / 2
		local nb_forks = 16
		local angle_diff = 360 / nb_forks
		for i = 0, nb_forks - 1 do
			local a = math.rad(rng.visualRange(0+i*angle_diff,angle_diff+i*angle_diff))
			local tx = x + math.floor(math.cos(a) * tg.radius)
			local ty = y + math.floor(math.sin(a) * tg.radius)
			game.level.map:particleEmitter(x, y, tg.radius, "temporal_lightning", {radius=tg.radius, grids=grids, tx=tx-x, ty=ty-y, nb_particles=25, life=8})
		end

		game:playSoundNear(self, "talents/lightning")
		return true
	end,
	info = function(self, t)
		local dam = t.getDamage(self, t)
		return ([[Mentally focus electricity into a ball of plasma and hurl it at the target.
		The plasma will explode on impact, dealing %0.1f Lightning damage within radius %d.
		This talent will apply cross tier Brainlock.
		The damage will increase with your Mindpower.]]):
		tformat(damDesc(self, DamageType.LIGHTNING, dam), self:getTalentRadius(t))
	end,
}

newTalent{
	name = "Iron Will", image = "talents/iron_will.png",
	type = {"psionic/focus", 4},
	require = psi_wil_req4,
	points = 5,
	mode = "passive",
	stunImmune = function(self, t) return self:combatTalentLimit(t, 1, 0.15, 0.40) end,
	cureChance = function(self, t) return self:combatTalentLimit(t, 1, 0.15, 0.30) end,
	passives = function(self, t, p)
		self:talentTemporaryValue(p, "stun_immune", t.stunImmune(self, t))
	end,
	callbackOnActBase = function(self, t)
		if not rng.percent(t.cureChance(self, t)*100) then return end
	
		local effs = {}
		-- Go through all spell effects
		for eff_id, p in table.stableScalarPairs(self.tmp) do
			local e = self.tempeffect_def[eff_id]
			if e.status == "detrimental" and e.type == "mental" then
				effs[#effs+1] = {"effect", eff_id}
			end
		end
		
		if #effs > 0 then
			local eff = rng.tableRemove(effs)
			self:removeEffect(eff[2])
			game.logSeen(self, "#ORCHID#%s has recovered!", self:getName():capitalize())
		end
	end,
	info = function(self, t)
		return ([[Your Iron Will improves your stun immunity by %d%% and gives you a %d%% chance of recovering from a random mental effect each turn.]]):
		tformat(t.stunImmune(self, t)*100, t.cureChance(self, t)*100)
	end,
}
