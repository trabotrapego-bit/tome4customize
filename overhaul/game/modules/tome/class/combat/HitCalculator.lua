-- ToME4 Overhaul. GPL-3.0-or-later.
local S = require "mod.class.combat.CombatScaling"
local H = {}
function H.chance(a, e, monster)
	if e <= 0 then return 100 end
	if a <= 0 then return 5 end
	local f = monster and 1-.95*e/(e+4*a) or 1.25*a/(a+.3*e)
	return math.max(5, math.min(100, math.floor(f*100+.5)))
end
function H.distanceFactor(distance)
	return 1-.9*math.min(1, math.max(0, (distance-2)/7))
end
function H.getHitChance(src, dst, ctx)
	local c = ctx or {}
	if not dst or src == dst or c.always or c.dot or not src.combatAttack or not dst.combatDefense then return 100 end
	local pc = S.playerSide(src)
	if pc and c.spell then return 100 end
	local dist = c.distance or (src.x and dst.x and core.fov.distance(src.x,src.y,dst.x,dst.y)) or 1
	local acc = c.atk or (c.ranged and src:combatAttackRanged(c.weapon,c.ammo) or src:combatAttack(c.weapon))
	local def = c.def or (c.ranged and dst:combatDefenseRanged() or dst:combatDefense())
	local factor = pc and H.distanceFactor(dist) or 1
	local a = math.floor(S.rating(acc,src)*factor)
	local e = S.evasion(def,dst)
	local chance = H.chance(a,e,not pc)
	if dst.evasion and not dst.no_evasion then chance = math.max(5, math.floor(chance*(1-dst.evasion/100)+.5)) end
	return chance, a, e, factor
end
-- Shared by all attackers, stored on the defender. Never called during preview.
function H.roll(src, dst, ctx)
	local chance,a,e = H.getHitChance(src,dst,ctx)
	local ok = true
	if chance < 100 then
		local now = game.turn
		if not dst.oh_entropy_turn or now - dst.oh_entropy_turn >= 10*S.entropyReset then
			dst.oh_entropy = rng.range(0,99)
		end
		dst.oh_entropy_turn = now
		local n = dst.oh_entropy + chance
		ok = n >= 100
		dst.oh_entropy = n % 100
	end
	S.trace("hit",src.uid,dst.uid,a,e,chance,ok)
	return ok, chance
end
function H.confirm(chance)
	return not chance or chance >= 100 or rng.percent(chance)
end
return H
