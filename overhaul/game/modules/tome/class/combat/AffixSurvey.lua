-- ToME4 Overhaul. GPL-3.0-or-later.
-- Only invoked in the separate, disposable combat test process.
local S = require "mod.class.combat.CombatScaling"
local D = require "mod.class.combat.DamageCalculator"
local out = print
local function send(tag, ...)
	local t = {"[AFFIX]",tag}
	for i=1,select("#",...) do
		local v=select(i,...)
		t[#t+1]=v==nil and "" or tostring(v):gsub("[\n\r\t]"," ")
	end
	out(table.concat(t,"\t"))
end
-- Keep the definition (including resolver parameters) separate from its rolls.
local function describe(t,depth)
	if type(t)=="function" then return "fn" end
	if type(t)~="table" then return tostring(t or "") end
	if depth==0 then return "..." end
	local kv={}
	for k,v in pairs(t) do
		if k~="self" and k~="__resolver" and k~="__CLASSNAME" then
			kv[#kv+1]=tostring(k).."="..describe(v,depth-1)
		end
	end
	table.sort(kv)
	return (t.__resolver and tostring(t.__resolver) or "").."{"..table.concat(kv,",").."}"
end
local function catalog(tag,path,list)
	for i,e in ipairs(list) do
		local extra={}
		for k,v in pairs(e) do
			if type(k)=="number" or type(v)=="function" then extra[k]=v end
		end
		local r=e.level_range or {}
		send(tag,path,i,e.name,e.prefix and "prefix" or e.suffix and "suffix" or e.addon and "addon" or "",
			e.rarity,r[1],r[2],e.greater_ego and 1 or 0,e.unique_ego,e.points,
			describe(e.power_source,2),describe(e.keywords,2),describe(e.themes or e.theme,2),
			describe(e.wielder,5),describe(e.combat,5),describe(extra,4))
	end
end

local function family(b)
	if b.subtype=="head" then return b.name:find("wizard") and "hat" or b.name:find("cap") and "cap" or "helm" end
	if b.subtype=="feet" then return b.name:find("leather") and "boots" or "metalboots" end
	if b.subtype=="hands" then return b.name:find("gloves") and "gloves" or "gauntlets" end
	return b.subtype
end
local function item(key,b,o,tag)
	local initial
	if o.subtype=="staff" then
		initial=(o.wielder.staff_attunement_more or {})[o.combat.element]
		o:commandStaff("LIGHTNING","magestaff")
	end
	local names={}
	for _,pair in ipairs(o.ego_list or {}) do names[#names+1]=pair[1].name or "?" end
	local w,c=o.wielder or {},o.combat or {}
	local mods={}
	local function put(k,v)
		if type(v)=="number" and v~=0 then mods[#mods+1]=k.."="..v end
	end
	local function numbers(prefix,m)
		for k,v in pairs(m or {}) do put(prefix..k,v) end
	end
	for _,k in ipairs({"combat_spellcrit","combat_physcrit","combat_generic_crit","combat_critical_power",
		"combat_spellpower","combat_damrange","max_mana","mana_regen","max_life","global_speed_add",
		"combat_spellspeed","all_talents_bonus_level","spells_bonus_level"}) do put(k,w[k]) end
	put("wil",(w.inc_stats or {})[game.player.STAT_WIL])
	if o.subtype=="staff" then
		put("staff_power",c.staff_power or c.dam)
		put("initial_more",initial)
		put("hands",o.twohanded and 2 or 1)
	end
	if __module_extra_info.weapon_survey then
		put("combat_mindcrit",w.combat_mindcrit)
		local hands=o.twohanded and 2 or 1
		if o.subtype~="staff" then put("hands",hands) end
		if w.survey_staff_prefix then put("trial_prefix",1) end
		if w.survey_flat then
			-- One local roll on the test item only, including on a randart.
			local scale=hands*b.material_level
			put("trial_flat",rng.range(2*scale,4*scale))
		end
	end
	numbers("m.",w.talents_types_mastery)
	numbers("i.",w.inc_damage)
	numbers("staff_more.",w.staff_attunement_more)
	numbers("p.",w.resists_pen)
	numbers("r.",D.flats(w,(b.subtype=="arrow" or b.subtype=="longbow") and c or nil,nil,true))
	if b.subtype=="arrow" or b.subtype=="longbow" then
		put("dam",c.dam)
		put("range",c.damrange)
		put("mult",c.dam_mult)
		put("crit",c.physcrit)
		put("power",c.crit_power)
	end
	table.sort(mods)
	send(tag or "item",key,b.name,o.name,table.concat(names,"|"),o.power_source and o.power_source.antimagic and 1 or 0,
		c.damtype,table.concat(mods,","))
end

-- Counterfactual suffix, inserted only into this disposable test's cached list.
-- Ordinary game, single/pair enumeration and the main baseline never use it.
local function trialSuffix(b)
	local staff=b.subtype=="staff"
	assert(staff or b.subtype=="mindstar")
	return require("mod.class.Object").new{
		name=" of resonance (test)",suffix=true,instant_resolve=true,unique_ego=true,
		keywords={trial_resonance=true},level_range={20,50},rarity=20,greater_ego=1,
		power_source=staff and {arcane=true} or {nature=true},wielder={survey_flat=1},
	}
end

-- A single shared slot. The study assigns one of the two effects offline
-- so that mastery and rank alternatives are evaluated on the same items.
local function trialStaffPrefix()
	return require("mod.class.Object").new{
		name="tutored (test) ",prefix=true,instant_resolve=true,unique_ego=true,
		keywords={trial_tutored=true},level_range={20,50},rarity=15,greater_ego=1,
		power_source={arcane=true},wielder={survey_staff_prefix=1},
	}
end
local function roll(z,l,b,quality,lev,t)
	if quality=="e" then
		local filter=game.state:entityFilterAlter(z,l,"object",{tome=table.clone(t)})
		return z:finishEntity(l,"object",b,filter.ego_chance)
	end
	local o=z:finishEntity(l,"object",b,{keep_egos=true,ego_chance=-1000})
	if quality=="b" then return o end
	local data={base=o,lev=lev}
	if quality=="r" then
		-- Same weak randart parameters as GameState.entityFilterPost (random elite).
		data.egos,data.greater_egos_bias,data.power_points_factor=1,0,1.5+lev/25
		data.nb_themes_add,data.nb_powers_add=1,2
	end
	return game.state:generateRandart(data)
end

-- Exercise the game's own talent getters and damage calculation independently
-- of the vectorised offline model. First bow case matches growth-curve.md.
local function reference(a,i)
	local tl=({1.3,3.9,5.2,6.5,6.5,6.5})[i]
	local s={player=true,getTalentLevel=function() return tl end,combatTalentScale=a.combatTalentScale,
		combatTalentWeaponDamage=a.combatTalentWeaponDamage,combatTalentSpellDamage=a.combatTalentSpellDamage,
		combatTalentSpellUtility=a.combatTalentSpellUtility}
	local function talent(id,f)
		local t=a:getTalentFromId(id)
		return t[f or "getDamage"](s,t)
	end
	s.combatTrainingPercentInc=function() return talent(a.T_MASTER_MARKSMAN,"getPercentInc") end
	local ammo={dam=({14,21,32,36,44,54})[i],ranged_project={PHYSICAL=({0,0,8,15,25,40})[i]}}
	local base=S.weaponBase(s,{},ammo)*1.2
	s.inc_damage={PHYSICAL=({0,10,20,35,65,115})[i]}
	local crit=1+.9*({.05,.10,.12,.15,.20,.25})[i]
	local bow=D.preview{source=s,base={PHYSICAL=base},flat=D.flats(s,{},ammo,true),crit=crit,
		effectiveness=(2+talent(a.T_STEADY_SHOT))/3}.total*.9
	s.inc_damage={all=11,LIGHTNING=20}
	local spell=D.preview{source=s,base={LIGHTNING=talent(a.T_LIGHTNING)*2/3},crit=1.345}.total
	send("check",i,tl,bow,spell,talent(a.T_CHAIN_LIGHTNING),talent(a.T_MANATHRUST),talent(a.T_SHOCK),
		talent(a.T_TEMPEST,"getLightningDamageIncrease"),talent(a.T_KEEN_SENSES,"getCriticalChance"))
end

-- Ask Zone.finishEntity for each single and each prefix + suffix in turn.
-- Keep the native power-source check, slot types, resolver and staff rules.
-- 55 is the high-peak checkpoint. These rolls never feed the chance model.
local function enumerate(z,l,groups,top)
	l.level,resolvers.current_level,game.player.level=55,55,46
	local paths=table.keys(groups)
	table.sort(paths)
	for _,path in ipairs(paths) do
		local b,list=top[path],groups[path]
		local pathkey=path:match("([^/]+)%.lua$")
		local scalar=type(b.egos_chance)=="number" or b.egos_chance.__resolver
		local double=not scalar and b.egos_chance.prefix and b.egos_chance.suffix
		if b.addons then z:generateEgoEntities(l,"object","addon",b.addons,b.__CLASSNAME) end
		send("stage",pathkey,b.name,double and "pair" or "one")
		for _,k in ipairs({"prefix","suffix",""}) do z:generateEgoEntities(l,"object",k,path,b.__CLASSNAME) end
		local function attempt(i,j)
			local x,y=list[i],list[j]
			local key=pathkey.."/"..i.."/"..(j or 0)
			if y and y.greater_ego and not x.greater_ego then x,y=y,x end
			local function matches(e) return e==x or e==y end
			local filter={tries={{special=matches},{special=matches}}}
			if y and x.greater_ego and not y.greater_ego then filter.tries[1].properties={"greater_ego"} end
			local xp,yp=x.power_source or {},y and y.power_source or {}
			if xp.arcane and yp.antimagic or xp.antimagic and yp.arcane then
				send("blocked",key,"arcane/antimagic")
				return
			end
			for n=1,160 do
				local o=z:finishEntity(l,"object",b,filter)
				if o.ego_list and #o.ego_list==(y and 2 or 1)+(b.addons and 1 or 0) then
					item(key,b,o,"example")
					return
				end
			end
			send("blocked",key,"unobserved")
		end
		for i,x in ipairs(list) do
			if x.rarity and x.level_range then
				attempt(i)
				if double and x.prefix then
					for j,y in ipairs(list) do
						if y.suffix and y.rarity and y.level_range then attempt(i,j) end
					end
				end
			end
		end
	end
end

local function survey()
	local a,z,l=game.player,game.zone,game.level
	assert(game.combat_rules=="poe2-v2")
	rng.seed(21122026)
	if tonumber(__module_extra_info.affix_survey)==-2 then
		assert(a.descriptor.subclass=="Alchemist")
		return require("mod.class.combat.SpellSurvey").run(a,send)
	end
	assert(a.descriptor.subclass=="Archmage")
	local all=require("mod.class.Object"):loadList("/data/general/objects/objects.lua",true)
	local groups,arts,bases,top,addons={},{},{},{},{}
	for i,b in ipairs(all) do
		if b.slot and b.rarity and not b.unique and b.level_range then
			send("base",i,b.name,b.type,b.subtype,b.slot,b.material_level,b.rarity,b.level_range[1],b.level_range[2],b.egos,b.randart_able)
			if b.egos then
				bases[family(b)..b.material_level]=b
				if not top[b.egos] or b.material_level>top[b.egos].material_level then top[b.egos]=b end
			end
			if b.egos and not groups[b.egos] then
				local list=z:getEgosList(l,"object",b.egos,b.__CLASSNAME)
				groups[b.egos]=list
				send("group",b.egos,#list)
				catalog("ego",b.egos,list)
			end
			if b.addons and not addons[b.addons] then
				addons[b.addons]=z:getEgosList(l,"object",b.addons,b.__CLASSNAME)
				catalog("addon",b.addons,addons[b.addons])
			end
			if b.randart_able and not arts[b.randart_able] then
				local list=engine.Object:loadList(b.randart_able)
				arts[b.randart_able]=list
				send("powers",b.randart_able,#list)
				catalog("power",b.randart_able,list)
			end
		end
	end
	local n=tonumber(__module_extra_info.affix_survey)
	if n==0 then return end
	z.base_level,z.specific_base_level,z.default_drops=1,{},nil
	if n==-1 then return enumerate(z,l,groups,top) end
	local plan=__module_extra_info.affix_plan or "1staff1e,1staff1b,2arrow2r,3ring3a,6longbow5e"
	for i,lev in ipairs({3,12,20,27,36,55}) do
		local pc=({3,12,20,27,36,46})[i]
		l.level,a.level,resolvers.current_level=lev,pc,lev
		local t=game.state:defaultEntityFilter(z,l,"object").tome
		t.money,t.lore,t.uniques,t.basic=0,0,0,0
		send("stage",i,pc,lev,z:level_adjust_level(l,"object"),t.ego,t.double_ego,t.greater,t.greater_normal,t.double_greater)
		reference(a,i)
		local refreshed={}
		for key in plan:gmatch("[^,]+") do
			local stage,f,q=key:match("^(%d)(%a+%d)(%a)$")
			if tonumber(stage)==i then
				local b=assert(bases[f],key)
				local trial=__module_extra_info.weapon_survey
				local list=groups[b.egos]
				-- Two independent batches using identical strata, with and without the new suffix.
				for pass=1,trial and 2 or 1 do
					local oldsize=#list
					if pass==2 or __module_extra_info.staff_prefix_survey then list[#list+1]=trialSuffix(b) end
					if pass==2 and __module_extra_info.staff_prefix_survey and b.material_level>=3 then
						list[#list+1]=trialStaffPrefix()
					end
					if trial or not refreshed[b.egos] then
						if b.addons then z:generateEgoEntities(l,"object","addon",b.addons,b.__CLASSNAME) end
						for _,k in ipairs({"prefix","suffix",""}) do z:generateEgoEntities(l,"object",k,b.egos,b.__CLASSNAME) end
						refreshed[b.egos]=true
					end
					local count=q=="b" and math.min(n,32) or n
					local got=0
					for tries=1,count*5 do
						local o=roll(z,l,b,q,lev,t)
						if o and (q~="e" or o.egoed) then
							item(key,b,o,trial and pass==1 and "control" or "item")
							got=got+1
							if got==count then break end
						end
					end
					assert(got==count,key.." missing rolls "..got)
					for j=#list,oldsize+1,-1 do list[j]=nil end
				end
			end
		end
	end
end
return {run=function()
	local ok,err=xpcall(survey,debug.traceback)
	if not ok then send("FAIL",err) else send("DONE") end
end}
