-- ToME4 Overhaul. GPL-3.0-or-later. Only loaded by the disposable affix test.
-- Read the final registered talents, including inherited spell flags and locked paths.
local actorLevel=50
local levels={1,2,3,4,5,6,1.3,2.6,3.9,5.2,6.5,7.8,7.75,8,8.25,9.1}
local function probe(a,t,f,level)
	local function own(other) return (type(other)=="table" and other.id or other)==t.id end
	local s=setmetatable({
		level=actorLevel, talents={}, sustain_talents={}, tmp={}, turn_procs={}, paradox=300,
		getTalentLevel=function(_,other) return own(other) and level or 0 end,
		getTalentLevelRaw=function(_,other) return own(other) and (level%1==0 and level<=5 and level or math.min(5,math.floor(level/1.3+.5))) or 0 end,
		-- The reference actor has no paradox resource pool. Force the neutral factor.
		getParadox=function() return 300 end,
		knowTalent=function(_,other) return own(other) end,
		isTalentActive=function() return nil end,
		spellCrit=function(_,v) return v end, mindCrit=function(_,v) return v end,
	}, {__index=a})
	local v=f(s,t)
	if type(v)=="number" then return v end
end
local function run(a,send)
	-- This is the disposable formula fixture, not a levelled campaign build.
	a.level=actorLevel
	send("probeLevel",a.level)
	local types=engine.interface.ActorTalents.talents_types_def
	for _,d in ipairs(engine.Birther.birth_descriptor_def.subclass) do
		send("class",d.name,type(d.talents_types))
		for _,field in ipairs({"talents_types","unlockable_talents_types"}) do
			if type(d[field])=="table" then
				for k,v in pairs(d[field]) do
					send("classTree",d.name,k,field,v[1] and 1 or 0,v[2],v[3])
				end
			end
		end
	end
	send("levels",unpack(levels))
	for _,l in ipairs(levels) do
		local s={getTalentLevel=function() return l end}
		send("checkSpell",l,a.combatTalentSpellDamage(s,{},20,230,10),
			a.combatTalentSpellDamage(s,{},20,230,300),a.combatTalentSpellDamage(s,{},15,150),
			a.combatTalentWeaponDamage(s,{},0.6,1.6))
		local bomb,repulse,att=a:getTalentFromId(a.T_THROW_BOMB),a:getTalentFromId(a.T_REPULSION_BLAST),a:getTalentFromId(a.T_ATTENUATE)
		local function test(power,gem,paradox)
			local actor=setmetatable({combatSpellpower=function() return power end,
				getParadox=function() return paradox end, getTalentLevel=s.getTalentLevel,
				isTalentActive=function() return nil end},{__index=a})
			local b=bomb.computeDamage(actor,bomb,{alchemist_power=power,alchemist_bomb={power=gem}})
			send("checkOther",l,power,gem,paradox,b,repulse.getDamage(actor,repulse),att.getDuration(actor,att))
		end
		test(10,0,150)
		test(150,0,300)
		test(150,20,675)
	end
	for _,tt in ipairs(types) do
		send("tree",tt.type,tt.name,tt.is_spell and 1 or 0,tt.hide and 1 or 0,tt.generic and 1 or 0,tt.allow_random and 1 or 0,#tt.talents)
		for _,t in ipairs(tt.talents) do
			send("talent",tt.type,t.id,t.name,t.type[2],t.mode,t.points,t.is_spell and 1 or 0,t.hide and 1 or 0,
				type(t.cooldown)=="number" and t.cooldown or "", t.base_crit, t.no_energy and 1 or 0)
			if t.is_spell or tt.is_spell then
				for k,f in pairs(t) do
					if type(k)=="string" and type(f)=="function" and k:sub(1,1)~="_" then
						local src=debug.getinfo(f,"S")
						send("source",t.id,k,src.source,src.linedefined,src.lastlinedefined)
						if k:find("^get") or k=="cooldown" then
							local values={}
							for i,l in ipairs(levels) do
								local ok,v=pcall(probe,a,t,f,l)
								if not ok then send("skip",t.id,k,v) break end
								if not v then break end
								values[i]=v
							end
							if #values==#levels then send("value",t.id,k,unpack(values)) end
						end
					end
				end
			end
		end
	end
	require("mod.class.combat.BombTests").run(a,send,levels)
end
return {run=run}
