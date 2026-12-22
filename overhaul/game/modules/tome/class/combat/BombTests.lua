-- ToME4 Overhaul. GPL-3.0-or-later. Final step of the disposable spell survey.
-- Uses the actual registered skills, gem definitions and damage projectors.
local S=require "mod.class.combat.CombatScaling"
local D=require "mod.class.combat.DamageCalculator"
local B=require "mod.class.combat.AlchemistBomb"
local P=require "mod.class.combat.CombatPreview"
local function near(x,y)
	assert(math.abs(x-y)<1e-5,("bomb expected %.8f, got %.8f"):format(y,x))
end

-- Independent 1.7.6 damage at the agreed power curve, without modern modifiers.
local function vanilla(l,high,gem)
	local power=(S.reference(l)+gem)/2
	local norm=high/((15+100)*((math.sqrt(5)-1)*.8+1))
	return ((15+power)*((math.sqrt(l)-1)*.8+1)*norm)^1.04
end

local function run(a,send,levels)
	local throw,shock=a:getTalentFromId(a.T_THROW_BOMB),a:getTalentFromId(a.T_SHOCKWAVE_BOMB)
	local gems=game.zone.object_list
	local birth=assert(a:hasAlchemistWeapon())
	assert(birth.material_level==1 and birth.alchemist_bomb.power==5)
	assert(birth:getTextualDesc(nil,a):toString():find("MORE",1,true))
	assert(a:getTalentFullDescription(throw):toString():find("MORE",1,true))
	assert(P.getSkillPreview(a,nil,throw).min)
	send("alchemistBirth",birth.name,birth:getNumber(),a:getTalentLevel(throw))
	local ammo
	local count=0
	a.hasAlchemistWeapon=function() return ammo end
	a.talents_types_mastery["spell/explosives"]=.3
	a.talents[throw.id],a.talents[shock.id]=5,5
	near(a:getTalentLevel(throw),6.5)
	a.inc_damage=setmetatable({all=30,PHYSICAL=20},{__index=function() return 0 end})
	a.staff_attunement_more={} -- isolate gem scaling from the random birth staff
	a.damage_more={10}
	a.added_spell_damage={PHYSICAL=20}
	assert(not P.getSkillPreview(a,nil,throw).min and not P.getSkillPreview(a,nil,shock).min)
	assert(throw.info(a,throw) and shock.info(a,shock))
	near(B.tier({}),1) near(B.tier({material_level=0}),1) near(B.tier({material_level=7}),5)
	for _,t in ipairs({throw,shock}) do
		local high=t==throw and 150 or 120
		local base=vanilla(6.5,high,20)
		for tier,name in ipairs({"AGATE","OPAL","ONYX","RUBY","DIAMOND"}) do
			ammo=assert(gems["ALCHEMIST_GEM_"..name],name):clone()
			assert(ammo.material_level==tier)
			assert(ammo.alchemist_bomb.power==tier*5)
			ammo.getNumber=function() return 2 end
			local gem=ammo.alchemist_power
			for _,l in ipairs(levels) do
				local actor=setmetatable({getTalentLevel=function() return l end},{__index=a})
				local normal=t.computeDamage(actor,t,{material_level=tier})
				local special=t.computeDamage(actor,t,ammo)
				near(normal,vanilla(l,high,gem))
				near(special,normal*(1+tier*.05))
				send("bombCurve",t.id,l,tier,gem,normal,special)
			end
			local plain=vanilla(6.5,high,gem)
			local multi=plain/base*(1+tier*.05)
			local value=t.computeDamage(a,t,ammo)
			near(value,base*multi)
			local p=P.getSkillPreview(a,nil,t)
			near(p.max.total,(base+20)*1.5*multi*1.1)
			near(p.max.detail.PHYSICAL.inc,50)
			near(p.max.detail.PHYSICAL.more,multi*1.1)
			local nextBase=vanilla(7.8,high,20)
			local nextMulti=vanilla(7.8,high,gem)/nextBase*(1+tier*.05)
			near(P.getSkillPreview(a,nil,t,nil,7.8).max.total,(nextBase+20)*1.5*nextMulti*1.1)
			assert(t.info(a,t):find(("%.1f"):format(p.max.total),1,true))
			assert(ammo:getTextualDesc(nil,a):toString():find(("%.2f"):format(100*(plain/base-1)),1,true))
			send("bomb",t.id,tier,name,base,plain,value,p.max.total)
		end
	end
	for id,kind in pairs({ACID_INFUSION="ACID",FIRE_INFUSION="FIRE",FROST_INFUSION="COLD",LIGHTNING_INFUSION="LIGHTNING"}) do
		a.sustain_talents["T_"..id]={}
		local p=P.getSkillPreview(a,nil,throw)
		assert(p.ctx.kind==kind and P.getSkillPreview(a,nil,shock).ctx.kind=="PHYSICAL")
		near(p.hi,vanilla(6.5,150,20)*(kind=="FIRE" and .5 or 1))
		near(p.max.detail[kind].more,vanilla(6.5,150,70)/vanilla(6.5,150,20)*1.25*1.1)
		assert(throw.info(a,throw):find(("%.1f"):format(p.max.total),1,true))
		a.sustain_talents["T_"..id]=nil
	end
	ammo.getNumber=function() return 1 end
	assert(P.getSkillPreview(a,nil,throw).min and not P.getSkillPreview(a,nil,shock).min)
	ammo.getNumber=function() return 2 end
	-- Isolate the target, cast timing, geometry and ammo source. Leave the damage
	-- projector, actor mitigation, actual action and talent calculations intact.
	local map=game.level.map
	a:doFOV()
	local x,y
	for i=a.x-1,a.x+1 do for j=a.y-1,a.y+1 do
		if map:isBound(i,j) and map.seens(i,j) and not map(i,j,map.ACTOR) and not map:checkEntity(i,j,map.TERRAIN,"block_move",a) then x,y=i,j end
	end end
	assert(x and y)
	local b=require("mod.class.NPC").new{name="BombDummy",display="d",color=colors.WHITE,
		type="humanoid",subtype="human",faction="enemies",max_life=100000,life=100000,
		rank=2,level=1,combat_armor=0,combat_def=0,combat={dam=5},resists={},knockback_immune=1,never_move=1,ai="dumb_talented_simple"}
	b:resolve() b:resolve(nil,true)
	game.zone:addEntity(game.level,b,"actor",x,y)
	b.life=b.max_life
	a.getTarget=function() return x,y end
	a.removeObject=function() count=count+1 return ammo end
	local project=a.project
	a.project=function(self,tg,tx,ty,fn)
		tg.filter=function(i,j) return i==x and j==y end
		return project(self,tg,tx,ty,fn)
	end
	a.spellCrit=function(_,v) return v end
	for n,t in ipairs({throw,shock,throw,throw}) do
		count=0
		a.turn_procs={}
		a.__talent_running=t
		if n==3 then a.talents[a.T_EXPLOSION_EXPERT]=5 end
		if n==4 then
			a.talents[a.T_EXPLOSION_EXPERT]=nil
			ammo=assert(gems.ALCHEMIST_GEM_FIRE_OPAL):clone()
		end
		local expected=P.getSkillPreview(a,b,t).max.total
		if n==3 then
			local base,_,_,more=B.parts(a,t,ammo)
			more[3]=100*a:callTalent(a.T_EXPLOSION_EXPERT,"minmax",1)
			assert(more[3]>0)
			expected=D.preview{source=a,target=b,talent=t,base={PHYSICAL=base},flat=a.added_spell_damage,more=more}.total
		elseif n==4 then
			expected=expected+D.preview{source=a,target=b,talent=t,base={FIRE=40},flat=a.added_spell_damage}.total
		end
		local before=b.life
		assert(t.action(a,t))
		assert(count==t.combat_profile.bomb)
		near(before-b.life,expected)
		send("bombHit",n,t.id,count,expected,before-b.life)
		if n==3 then
			-- Repeat the same physical blast, including the gem and terrain
			-- multipliers. Staff attunement must scale the main hit exactly once.
			local plain=P.getSkillPreview(a,b,t).max.total
			local bonus=S.staffMore(30)
			near(bonus,35)
			local handle=a:addTemporaryValue("staff_attunement_more",{PHYSICAL=bonus})
			near(P.getSkillPreview(a,b,t).max.total,plain*(1+bonus/100))
			count,a.turn_procs,before=0,{},b.life
			assert(t.action(a,t) and count==1)
			near(before-b.life,expected*(1+bonus/100))
			a:removeTemporaryValue("staff_attunement_more",handle)
			near(P.getSkillPreview(a,b,t).max.total,plain)
			print("[OH TEST] attuned bomb",expected,before-b.life)
		end
	end
	-- Complete spell/explosives at level 50. Override only the wall layout of
	-- the radius test: native circle projection still determines every grid.
	a.talents[a.T_EXPLOSION_EXPERT]=5
	a.talents[a.T_ALCHEMIST_PROTECTION]=5
	a:updateTalentPassives(a.T_ALCHEMIST_PROTECTION)
	for _,id in ipairs({throw.id,a.T_ALCHEMIST_PROTECTION,a.T_EXPLOSION_EXPERT,shock.id}) do
		assert(a:getTalentLevelRaw(id)==5)
		near(a:getTalentLevel(id),6.5)
	end
	assert(a.level==50 and a:getTalentRadius(throw)==6 and a:getTalentRadius(shock)==2)
	send("bombTree",a.level,5,5,5,5,a:getTalentRadius(throw),a:getTalentRadius(shock),
		a:callTalent(a.T_ALCHEMIST_PROTECTION,"getResists"))
	a.inc_damage.all,a.inc_damage.PHYSICAL=0,0
	a.damage_more,a.added_spell_damage={},{}
	-- Use two adjacent clear squares well away from the edge of the test map.
	local function centre()
		for i=8,map.w-9 do for j=8,map.h-9 do
			if not map:checkAllEntities(i,j,"block_move") and not map:checkAllEntities(i-1,j,"block_move")
			and not map(i,j,map.ACTOR) and not map(i-1,j,map.ACTOR) then return i,j end
		end end
	end
	x,y=centre()
	assert(x and y)
	local move=require("engine.Actor").move
	move(a,x-1,y,true)
	move(b,x,y,true)
	a:doFOV()
	for _,shape in ipairs({"open","wall","corner","corridor"}) do
		local grids
		a.project=function(self,tg,tx,ty,fn)
			assert(tx==x and ty==y and not tg.filter)
			tg.block_radius=function(_,i,j)
				if shape=="wall" then return i>x end
				if shape=="corner" then return i>x or j>y end
				if shape=="corridor" then return j~=y end
				return false
			end
			local g,sx,sy=project(self,tg,tx,ty,function(i,j,...)
				-- Do not damage unrelated actors from the generated starting zone.
				if i==x and j==y or i==a.x and j==a.y then return fn(i,j,...) end
			end)
			assert(sx==x and sy==y)
			local n=0
			for _,ys in pairs(g) do for _ in pairs(ys) do n=n+1 end end
			assert(n>0 and (not grids or grids==n))
			grids=n
			return g,sx,sy
		end
		for _,name in ipairs({"MOONSTONE","DIAMOND"}) do
			ammo=assert(gems["ALCHEMIST_GEM_"..name]):clone()
			ammo.getNumber=function() return 2 end
			assert(ammo.material_level==5 and not ammo.alchemist_bomb.splash)
			for _,t in ipairs({throw,shock}) do
				count,grids=0,nil
				a.turn_procs={}
				a.__talent_running=t
				local before,selfLife=b.life,a.life
				assert(t.action(a,t))
				assert(count==t.combat_profile.bomb)
				near(a.life,selfLife)
				local more=t==throw and a:callTalent(a.T_EXPLOSION_EXPERT,"minmax",grids) or 0
				local expected=vanilla(6.5,t==throw and 150 or 120,70)*(name=="DIAMOND" and 1.25 or 1)*(1+more)
				send("bombTerrain",shape,t.id,name,grids,more*100,expected,before-b.life)
				near(before-b.life,expected)
			end
		end
	end
	a.__talent_running=nil
end
return {run=run}
