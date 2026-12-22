-- ToME4 Overhaul. GPL-3.0-or-later.
-- Fixed, reproducible fixtures based on data/general/{objects/2hswords,npcs/troll}.lua.
-- The baseline is the 1.7.6 ordinary attack with no critical hit, proc or active skill.
local S=require "mod.class.combat.CombatScaling"
local D=require "mod.class.combat.DamageCalculator"
local H=require "mod.class.combat.HitCalculator"
local cases={
-- lv  str weapon apr mastery   atk def armour   target HP armour def
	{1,  15,14,1,1.3,   21,2,6,    70,4,0},
	{5,  21,18,1,2.6,   24,3,8,   130,7,0},
	{10, 30,23,2,3.9,   28,4,10,  230,9,3},
	{25, 51,40,2,5.2,   33,6,18,  440,12,4},
	{50, 70,60,4,6.5,   44,8,25,  850,16,8},
}
local function median(v)
	table.sort(v)
	return v[(#v+1)/2]
end
local function sample(player,f,old)
	local lv,str,dam,apr,tl,atk,def,arm,hp,ea,ed=unpack(f)
	local mastery=math.sqrt(tl/5)/1.5
	local function vanilla(str,power,mod,base,training)
		local phys=player:rescaleCombatStats(str+power)
		local stat=player:rescaleCombatStats(mod*str,45,1/3)
		return player:rescaleDamage(.3*(phys+stat)*(.5+.5*math.sqrt(base/10))*(1+training))
	end
	local pc={level=lv,player=true,combatTrainingPercentInc=function() return mastery end}
	local mob={level=lv,combat={dam=9+lv}}
	local outgoing=old and vanilla(str,30,1.2,dam,mastery) or S.weaponBase(pc,{dam=dam})
	local incoming=old and vanilla(19+lv,0,.8,9+lv,0) or S.weaponBase(mob,mob.combat)
	local function chance(att,ev,actor,dst)
		if old then return math.max(0,math.min(100,math.ceil(50+2.5*(att-ev)))) end
		return H.chance(math.floor(S.rating(att,actor)),S.evasion(ev,dst),not actor.player)
	end
	local function damage(v,armor,penetration,monster)
		if old then return v-math.min(.3*v,math.max(0,armor-penetration)) end
		return D.preview{base={PHYSICAL=v},armour=S.armourValue(armor,penetration,30),monster=monster}.total
	end
	local pcHit=chance(atk,ed,pc,mob)
	local mobHit=chance(4,def,mob,pc)
	local turns,taken,hits={},{},{}
	for trial=1,101 do
		-- Park-Miller stream per trial. Identical draws on both sides, independent of game RNG.
		local seed=trial*10133+lv
		local function draw()
			seed=seed*16807%2147483647
			return seed/2147483647
		end
		local function test(entropy,p)
			local roll=draw()*100
			if old then return roll<p,entropy end
			return entropy+p>=100,(entropy+p)%100
		end
		local ent,rem,n=draw()*100,hp,0
		local other=draw()*100
		local total=0
		for i=1,10 do
			local ok
			ok,other=test(other,mobHit)
			local loss=damage(incoming*(1+.1*draw()),arm,6,false)
			hits[#hits+1]=loss
			if ok then total=total+loss end
		end
		while rem>0 and n<100 do
			local ok
			ok,ent=test(ent,pcHit)
			local dealt=damage(outgoing*(1+.6*draw()),ea,apr,true)
			if ok then rem=rem-dealt end
			n=n+1
		end
		turns[trial],taken[trial]=n,total
	end
	table.sort(hits)
	return {outgoing,median(turns),median(taken),(hits[505]+hits[506])/2,pcHit,mobHit}
end
local function run(player)
	local prevW,prevS=0,0
	for _,f in ipairs(cases) do
		local old,now=sample(player,f,true),sample(player,f,false)
		local spell=S.talent(f[5],25,290)*.5
		print("[OH BALANCE]",f[1],table.concat(old,","),table.concat(now,","),spell)
		if f[1]<=10 then
			for i=2,4 do assert(math.abs(now[i]/old[i]-1)<=.20,"balance deviation: "..f[1].."/"..i) end
		end
		assert(now[1]>prevW and spell>prevS)
		prevW,prevS=now[1],spell
	end
end
return {run=run}
