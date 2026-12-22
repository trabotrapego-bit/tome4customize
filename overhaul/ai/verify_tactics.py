"""Replay public decision boundaries against the real Lua rule evaluator."""
import json
import subprocess
import verify_ai as qa
from battle import preset,validate
from build_ai import ROOT,WORK


def lua(data):
    if isinstance(data,dict):
        return "{"+",".join("["+lua(k)+"]="+lua(v) for k,v in data.items())+"}"
    if isinstance(data,list):return "{"+",".join(map(lua,data))+"}"
    if data is None:return "nil"
    return json.dumps(data,ensure_ascii=False)


def select(hero,predicate):
    plan=preset(hero)["battle"]["plan"]
    validate(plan)
    return next(r for r in plan["rules"] if predicate(r))


def run():
    for hero in ("Archer","Alchemist","Berserker","Archmage","Necromancer"):
        battle=preset(hero)["battle"]
        plan=battle.get("bossPlan") or battle["plan"]
        validate(plan)
        assert plan.get("skipTargets")
    for incorrect in ([],[{}],["bad"],[{"foes":False}],[{"hpBelow":2}]):
        try:validate(dict(plan,skipTargets=incorrect))
        except ValueError:continue
        raise AssertionError(incorrect)
    gloom=select("Berserker",lambda r:r.get("skill")=="@wait" and r.get("interrupt") and r.get("self"))
    cleanser=select("Berserker",lambda r:r.get("skill")=="@cleanse")
    far=select("Alchemist",lambda r:r.get("skill")=="@wait" and r.get("once"))
    ranged=select("Archer",lambda r:r.get("skill")=="@approach")
    shoot=select("Archer",lambda r:r.get("skill")=="T_SHOOT" and "prefer" in r)
    boss=preset("Archer")["battle"]["bossPlan"]
    guard=select("Archmage",lambda r:r.get("onProjectile"))
    for patch in (dict(self=False),dict(skill="@wait"),dict(onProjectile="yes"),dict(recover=True)):
        try:validate(dict(boss,rules=[dict(guard,**patch)]))
        except ValueError:continue
        raise AssertionError(patch)
    validate(boss)
    validate(dict(boss,rules=[dict(shoot,clearTerrain=True),
                   dict(label="沿可见地形找射线",skill="@approach",rangeSkill="T_SHOOT",clearTerrain=True,searchCells=256)]))
    for limit in (0,385,False,1.5):
        try:validate(dict(boss,rules=[dict(label="test",skill="@approach",rangeSkill="T_SHOOT",
                                           clearTerrain=True,searchCells=limit)]))
        except ValueError:continue
        raise AssertionError(limit)
    for bad in (dict(skill="@wait"),dict(skill="@approach"),dict(skill="T_SHOOT",self=True),
                dict(skill="T_SHOOT",target="ally"),dict(skill="T_SHOOT",clearTerrain="yes")):
        try:validate(dict(boss,rules=[dict({"label":"test","clearTerrain":True},**bad)]))
        except ValueError:continue
        raise AssertionError(bad)
    shield=next(r for r in boss["rules"] if r["skill"]=="@wild" and r.get("when",{}).get("effect")=="EFF_BURNING")
    pressure=next(r for r in boss["rules"] if r["skill"]=="@regeneration")
    attack=next(r for r in boss["rules"] if r["skill"]=="T_SHOOT" and not r.get("when"))
    repair=select("Alchemist",lambda r:r.get("skill")=="T_REFIT_GOLEM")
    reflect=[r for r in boss["rules"] if "minReflect" in r.get("when",{})]
    assert len(reflect)==3
    for v in [{"minReflect":True},{"minReflect":-1},{"minReflect":50,"maxReflect":20}]:
        try:validate(dict(boss,rules=[dict(attack,when=v)]))
        except ValueError:continue
        raise AssertionError(v)
    for span in ({"minPct":.1},{"max":1.5},{"min":-1},{"min":True}):
        try:validate(dict(name="test",subclass="Alchemist",rules=[dict(repair,when=dict(resource=dict(gems=span)))]))
        except ValueError:continue
        raise AssertionError(span)
    for rest in (None,{},{"life":.89},{"mana":True},{"stamina":1.01},{"other":.5}):
        try:validate(dict(boss,rest=rest))
        except ValueError:continue
        raise AssertionError(rest)
    for v in [[],[{}],[{"minRange":3,"maxRange":2}],[True],[{"bad":1}],[{"maxRange":1}]*9]:
        try:validate(dict(name="test",subclass="Archer",rules=[dict(shoot,prefer=v)]))
        except ValueError:continue
        raise AssertionError(v)
    for v in [0,-1,True,1.1,10001]:
        try:validate(dict(name="test",subclass="Berserker",rules=[dict(gloom,maxUses=v)]))
        except ValueError:continue
        raise AssertionError(v)
    # The bundled minilua only ships a subset of Lua's base library. Supply
    # iterators and the tiny game-facing test doubles used at an input boundary.
    body="local gloom,cleanser,far,ranged,shoot,shield,pressure,attack,repair,reflect="+",".join(map(lua,[gloom,cleanser,far,ranged,shoot,shield,pressure,attack,repair,reflect]))+"\n"+r'''
function pairs(a) return next,a,nil end
function ipairs(a)
    return function(t,i) i=i+1 if t[i]~=nil then return i,t[i] end end,a,0
end
math={huge=10000000,max=function(a,b) if a>b then return a else return b end end,
      min=function(a,b) if a<b then return a else return b end end}
local trace={actions=2771,event=function() end}
math.floor=function(a)return a-a%1 end
core={fov={distance=function(x,y,tx,ty) return math.max(math.max(x-tx,tx-x),math.max(y-ty,ty-y)) end}}
local libs={["mod.class.ai.Trace"]=trace,["mod.class.ai.Position"]={},["mod.class.ai.View"]={},["engine.DamageType"]={}}
function require(k) return assert(libs[k],k) end
libs["mod.class.ai.Conditions"]=assert(loadfile("overhaul/ai/lua/Conditions.lua"))()
libs["mod.class.ai.Position"]=assert(loadfile("overhaul/ai/lua/Position.lua"))()
local encounter=assert(loadfile("overhaul/ai/lua/Encounter.lua"))()
local effect="EFF_GLOOM_CONFUSED"
local wild="T_INFUSION:_WILD_1"
local player={x=15,y=31,max_life=201.75,inven={},tmp={},tempeffect_def={},talents_def={[wild]={short_name="WILD_1"}}}
local target={x=14,y=31,rank=2,life=40.7826,max_life=100,getName=function()return "bear" end}
player.tempeffect_def[effect]={status="detrimental",type="mental",subtype={gloom=true,confusion=true}}
function player:hasEffect(id)return self.tmp[id] end
function player:attr(k)return k=="confused" and self.tmp[effect] end
function player:waitTurn()trace.actions=trace.actions+1 end
function player:knowTalent(k)return k==wild end
function player:isTalentCoolingDown()return false end
function player:getInscriptionData()return {what={physical=true,mental=self.mental}} end
local function cast(a,id,b)
    assert(id==wild and a==player and b==player)
    trace.actions=trace.actions+1
    return true
end
local plan={rules={cleanser,gloom}}
local function act(s,life,loss,enemies)
    return encounter.decide(player,{},s,target,enemies or {{actor=target}},life or .81885854,cast,plan,loss)
end
player.tmp[effect]={dur=3}
local state={cost={}}
for i=1,3 do
    local n=trace.actions
    assert(act(state)==nil and trace.actions==n+1 and state.cost.combat.skill=="@wait","bounded recovery")
end
assert(act(state)=="impaired","maxUses")
assert(act({cost={}},.79)=="impaired","low hp")
assert(act({cost={}},.95,60)=="impaired","heavy damage")
assert(act({cost={}},.9,0,{{actor=target},{actor=target}})=="impaired","surrounded")
assert(act({cost={},bossStart=1},.95)=="impaired","boss")
player.tmp[effect].dur=4
assert(act({cost={}})=="impaired","long effect")
player.mental=true
state={cost={}}
assert(act(state)==nil and state.cost.combat.skill==wild,"mental cleanse")
player.tmp[effect]=nil
target.x=24
plan={rules={far}}
state={cost={}}
assert(act(state)==nil and state.cost.combat.skill=="@wait","far enemy")
assert(act(state)=="tactics","only one wait")
target.x=16
plan={rules={{maxUses=1,combo={{skill="@wait"},{skill="@wait"}}}}}
state={cost={}}
assert(act(state)==nil and state.fight.counts[1]==1,"start combo")
assert(act(state)==nil and state.fight.counts[1]==1,"finish combo")
assert(act(state)=="tactics","combo limit")
-- Eight tiles to the target. Only two dry, known cells on our bank.
local grid={w=10,h=1,TERRAIN=1,TRAP=2,ACTOR=3}
function grid:isBound(x,y)return y==0 and x>=0 and x<self.w end
function grid.seens(x,y)return true end
setmetatable(grid,{__call=function(m,x,y,layer)
    if layer==m.TERRAIN then return {air_level=x>=3 and -20 or nil} end
end})
game={level={map=grid}}
player.x,player.y,target.x,target.y=0,0,8,0
function player:knowTalent(k)return k=="T_SHOOT" end
function player:hasArcheryWeapon()return true end
player.talents_def.T_SHOOT={}
function player:canMove()return true end
function player:getTalentRange(t)return self.bow_range end
function player:attackOrMoveDir(dir)
    assert(dir==6,"walk on dry land")
    self.x=self.x+1
    trace.actions=trace.actions+1
end
plan={rules={ranged}}
state={cost={}}
player.bow_range=4
assert(act(state)=="tactics" and player.x==0,"no dry firing position")
player.bow_range=6
assert(act(state)==nil and player.x==1,"enter actual reach")
assert(act(state)==nil and player.x==2,"two steps to bank")
assert(act(state)=="tactics" and player.x==2,"stop walking in range")
-- A stationary enemy in the light, four tiles beyond bow range. Mock an
-- unlit gap and fail if navigation tries to inspect its terrain or actors.
grid.w=11
player.x,target.x=0,10
local light=2
function grid.seens(x,y)return x<=light or x==10 end
function grid.has_seens(x,y)return false end
function grid.remembers(x,y)return false end
local hazard
setmetatable(grid,{__call=function(m,x,y,layer)
    assert(grid.seens(x,y),"reading unknown terrain")
    if layer==m.TERRAIN then return {} end
    if layer==m.TRAP and x==hazard then return {knownBy=function()return true end} end
end})
local frontier
function trace.event(kind,data)frontier=data.frontier end
state={cost={}}
hazard=1
assert(act(state)=="tactics" and player.x==0,"known trap blocks advance")
hazard=nil
assert(not libs["mod.class.ai.Position"].advance(player,target,6),"last sighting cannot scout")
assert(act(state)==nil and player.x==1 and frontier,"move toward edge")
assert(act(state)==nil and player.x==2 and frontier,"one step per boundary")
assert(act(state)=="tactics" and player.x==2,"never step into unknown")
light=5
assert(act(state)==nil and player.x==3 and not frontier,"prefer complete route")
assert(act(state)==nil and player.x==4 and not frontier,"reach newly visible firing position")
-- Batch 122, three adjacent enemies. Only the actors in the current list
-- can be selected. The click target is tested without simulating damage.
player.x,player.y=39,6
function player:getTalentRadius()return 1 end
target.x,target.y,target.life=38,5,36
function target:getName()return "skeleton warrior" end
local mage={x=38,y=7,life=83,max_life=135,getName=function()return "skeleton mage" end}
local guard={x=38,y=6,life=130,max_life=130,getName=function()return "degenerated skeleton warrior" end}
local seen={{actor=target},{actor=guard},{actor=mage}}
local chosen
function trace.event(kind,data)
    if kind=="tactic" then trace.preferred=data.preferred end
end
cast=function(p,id,a)
    assert(id=="T_SHOOT")
    chosen=a
    trace.actions=trace.actions+1
    return true
end
local function checkAim(expected,priority,s,manual)
    chosen=nil
    assert(encounter.decide(player,manual or {},s or {cost={}},target,seen,.93,cast,plan,0)==nil)
    assert(chosen==expected and trace.preferred==priority,"priority targeting")
end
-- Exercise the shipped, name-independent selectors on unrelated enemies.
plan={rules={shoot}}
guard.rank=3
checkAim(target,1)
target.life=target.max_life
checkAim(guard,2)
target.life=36
guard.rank=nil
-- The controller is permitted to exclude an invulnerable target, but never
-- to substitute a different target for an explicit manual focus.
plan.skipTargets={{name="skeleton warrior"}}
checkAim(guard,3)
assert(encounter.decide(player,{focus="skeleton warrior"},{cost={}},target,seen,.93,cast,plan,0)=="tactics")
assert(act({cost={}})=="tactics")
plan={rules={{skill="@wait",target="boss"}},skipTargets={{name="skeleton warrior"}}}
assert(act({cost={}})==nil)
plan={rules={shoot}}
-- Historic named selectors remain supported in user plans.
shoot.prefer={{name="skeleton mage",maxRange=1}}
checkAim(mage,1)
checkAim(target,nil,nil,{focus="skeleton warrior"})
mage.x=36
checkAim(target,nil)
shoot.prefer[2]={name="degenerated skeleton warrior"}
checkAim(guard,2)
mage.x=38
checkAim(mage,1)
shoot.target="weakest"
shoot.when={foeBelow=.5}
checkAim(target,nil)
shoot.when=nil
mage.x=25
shoot.prefer[1].maxRange=20
checkAim(guard,2)
mage.x=38
seen[3]=nil
checkAim(guard,2)
seen[3]={actor=mage}
shoot.target=nil
plan={rules={{combo={shoot,shoot}}}}
state={cost={}}
checkAim(mage,1,state)
shoot.prefer={{name="skeleton warrior"}}
checkAim(mage,nil,state)
-- Batch 129. The caster was the only source of damage while fighting Bill.
local regen="T_INFUSION:_REGENERATION_1"
function player:knowTalent(id)return id==wild or id==regen or id=="T_SHOOT" end
function player:isTalentCoolingDown(id)return self.cool==id end
function target:getName()return "Bill the Stone Troll" end
function mage:getName()return "Forest Troll Hedge-Wizard" end
player.x,player.y,target.x,target.y,mage.x,mage.y,guard.x,guard.y=10,14,9,11,14,11,11,10
attack.prefer={{name="Forest Troll Hedge-Wizard"}}
plan={rules={shield,pressure,attack}}
local function bossTurn(hp,expected,victim)
    local used
    local function apply(p,id,a)
        used=id
        assert(a==victim,"boss target")
        if id~=wild then trace.actions=trace.actions+1 end
        return true
    end
    encounter.decide(player,{}, {cost={},bossStart=1},target,seen,hp,apply,plan,0)
    assert(used==expected,"boss skill")
end
bossTurn(.99,"T_SHOOT",mage)
seen[3]=nil
bossTurn(.79,"T_SHOOT",target)
seen[3]={actor=mage}
bossTurn(.79,regen,player)
player.tmp.EFF_BURNING={dur=3}
bossTurn(.79,wild,player)
player.cool=wild
bossTurn(.79,regen,player)
player.cool=nil
player.tmp.EFF_PAIN_SUPPRESSION={dur=2}
player.tmp.EFF_REGENERATION={dur=2}
bossTurn(.79,"T_SHOOT",mage)
-- Batch 212. Mana is active. Dormant stamina starts at zero, and is not
-- evidence that the Alchemist needs to rest.
local match=libs["mod.class.ai.Conditions"]
do
    local z={p={life=65,max_life=100},hp=265/300}
    assert(match.matches({rawHpBelow=.7,hpAbove=.85},z))
    assert(not match.matches({rawHpAbove=.65},z) and not match.matches({rawHpBelow=.65},z))
    z.p.life=-10
    assert(match.matches({rawHpBelow=0},z) and not match.matches({rawHpAbove=0},z))
    z.p.x,z.p.y=10,12
    z.enemies={{actor={x=11,y=19}},{actor={x=13,y=12}}}
    assert(match.matches({minEnemyDistance=3},z))
    assert(not match.matches({minEnemyDistance=4},z))
end
player.resources_def={stamina={maxname="max_stamina",talent="st"},mana={maxname="max_mana",talent="mp"}}
player.talents={mp=1}
player.life,player.max_life,player.life_regen,player.tmp=106,106,.25,{}
player.stamina,player.max_stamina,player.mana,player.max_mana=0,100,105,105
assert(not match.shouldRest(player),"inactive stamina")
player.mana=66
assert(match.shouldRest(player),"mana low")
assert(not match.shouldRest(player,{rest={mana=.55}}),"configured mana")
player.talents={st=1}
assert(match.shouldRest(player),"active stamina")
player.stamina=80
assert(not match.shouldRest(player),"ignore inactive mana")
player.life=102
assert(match.shouldRest(player),"default health")
local fast={rest={life=.94,stamina=.72}}
assert(not match.shouldRest(player,fast),"healing while walking")
player.life_regen=0
assert(match.shouldRest(player,fast),"no natural healing")
player.life_regen=.2
player.tmp[effect]={dur=3}
assert(match.shouldRest(player,fast),"debuff")
player.tmp={}
player.life=98
assert(match.shouldRest(player,fast),"low health")
player.life=106
player.stamina=76
assert(not match.shouldRest(player,fast),"configured stamina")
assert(match.matches({stamina=75},{p=player}),"stamina skill gate")
player.talents={mp=1}
assert(not match.matches({stamina=75},{p=player}),"inactive skill gate")
-- Batch 311. Refit is a self-cast spell conditional on the visible golem.
local golem={x=4,y=0,life=65.5,max_life=129.8,getName=function()return "golem" end}
player.x,player.y,target.x,target.y=1,0,2,0
player.alchemy_golem=golem
local gems={count=5,getNumber=function(self)return self.count end}
function player:hasAlchemistWeapon()return gems end
function player:knowTalent(k)return k=="T_REFIT_GOLEM" end
player.talents_def.T_REFIT_GOLEM={}
function player:canSee(a)return not a.hidden end
function player:reactionToward(a)return a==golem and 1 or -1 end
local occupant=golem
setmetatable(grid,{__call=function(m,x,y,layer)
    if layer==m.TERRAIN then return {} end
    if layer==m.ACTOR then return occupant end
end})
local function repaired(s,hp)
    local used=false
    local function apply(p,id,a)
        assert(a==player and id=="T_REFIT_GOLEM")
        used=true
        trace.actions=trace.actions+1
        return true
    end
    encounter.decide(player,{task="floor"},s or {cost={}},target,{{actor=target}},hp or .99,apply,plan,0)
    return used
end
plan={rules={repair}}
state={cost={},foe="caster"}
assert(repaired(state) and state.foe=="caster","repair a living ally at range")
assert(not repaired(state),"once")
assert(not repaired(nil,.70),"owner hurt")
gems.count=4
assert(not repaired(),"preserve gems for bombs")
gems.count=5
player.mana=24
assert(not repaired(),"reserve mana")
player.mana=25
golem.hidden=true
assert(not repaired(),"invisible")
golem.hidden=nil
light=2
assert(not repaired(),"out of sight")
light=5
occupant=target
assert(not repaired(),"different occupant")
occupant=golem
golem.dead=true
assert(not repaired(),"no resurrection")
golem.dead=nil
golem.life=100
assert(not repaired(),"not injured enough")
-- Batch 353. The shield text identifies reflected damage before shooting.
player.x,player.y,target.x,target.y=4,0,1,0
light=5
occupant=nil
function player:knowTalent(id)return id=="T_SHOOT" end
function target:hasEffect(k)return self.shieldUp and k=="EFF_DAMAGE_SHIELD" end
function target:getName()return "Forest Troll Hedge-Wizard" end
target.damage_shield_absorb,target.damage_shield_reflect=221,100
assert(match.reflect(target)==0,"no public effect")
target.shieldUp=true
assert(match.reflect(target)==100,"visible shield")
assert(not match.matches({maxReflect=0},{p=player},target,3,1),"reject reflected shots")
target.damage_shield_absorb=0
assert(match.reflect(target)==0,"broken shield")
target.damage_shield_absorb=221
target.damage_shield_reflect=0
assert(match.matches({maxReflect=0},{p=player},target,3,1),"plain absorb")
target.damage_shield_reflect=100
plan={rules={reflect[1],reflect[2],reflect[3],shoot}}
state={cost={}}
cast=function()assert(false,"shot into reflection")end
assert(act(state)==nil and player.x==5 and state.cost.combat.skill=="@retreat","visible retreat")
assert(act(state)==nil and state.cost.combat.skill=="@wait","no visible escape")
assert(act(state)==nil and state.cost.combat.skill=="@wait","bounded wait")
assert(act(state)=="policy-stop","do not attack a persistent shield")
assert(act({cost={}},.70)=="policy-stop","no wait at lower health")
target.shieldUp=false
cast=function(p,id,a)assert(id=="T_SHOOT" and a==target)trace.actions=trace.actions+1 return true end
assert(act(state)==nil and state.cost.combat.skill=="T_SHOOT","resume after expiration")
-- Incoming shots with no visible shooter. The only lateral landing is x=5.
libs["mod.class.ai.Encounter"]=encounter
local policy=assert(loadfile("overhaul/ai/lua/Policy.lua"))()
local before={health=35,cap=18}
assert(policy.lifeLoss(before,{life=18,max_life=18})==0)
assert(policy.lifeLoss(before,{life=17,max_life=18})==18)
assert(policy.lifeLoss(before,{life=19,max_life=19})==16)
do
    local zone=game.zone
    game.zone={}
    for test=1,14 do
        local waited=0
        local p={x=5,y=9,life=278.6,max_life=319,die_at=0,never_move=1,encumbered=true,
                 EFF_REGENERATION="regen",EFF_INFUSION_COOLDOWN="cd",tmp={regen={},cd={}},
                 tempeffect_def={cd={status="detrimental"},regen={status="beneficial"},poison={status="detrimental"}}}
        function p:waitTurn() waited=waited+1 end
        function p:hasEffect(id) return self.tmp[id] end
        function p:attr(k) return self[k] end
        function p:spotHostiles() return test==2 and {{projectile=true}} or test==3 and {{actor={}}} or {} end
        local plan={task="floor"}
        local state={level=game.level,picked={action=trace.actions-1,x=5,y=9,life=256.6}}
        if test==4 then p.tmp.regen=nil end
        if test==5 then p.tmp.poison={} end
        if test==6 then p.never_move=2 end
        if test==7 then state.picked.life=270 end
        if test==8 then state.picked.x=6 end
        if test==9 then state.picked.action=trace.actions-2 end
        if test==10 then p.life=319 end
        if test==11 then p.life=235 end
        if test==12 then plan.task="wait" end
        if test==13 then p.air,p.max_air,p.air_regen=100,100,-1 end
        if test==14 then game.zone.no_autoexplore=true end
        local result=policy.decide(p,plan,state)
        if test==1 then
            assert(not result and waited==1 and trace.verb=="recover-load")
            assert(policy.decide(p,plan,state)=="encumbered" and waited==1)
        else assert(result=="encumbered" and waited==0) end
    end
    game.zone=zone
end
local cone={requires_target=true,target=true}
local caster={getTalentRange=function()return 0 end}
function caster:getTalentTarget()return {type="cone",radius=5} end
assert(encounter.reach(caster,cone)==5)
function caster:getTalentTarget()return {type="ball",radius=5} end
assert(encounter.reach(caster,cone)==0)
libs["mod.class.ai.View"].visible=function()return {{summoned=true},{summoned=true,hostile=true},{}} end
assert(match.matches({minSummons=1,maxSummons=1},{p=player},target,3,1))
assert(not match.matches({maxSummons=0},{p=player},target,3,1))
assert(not match.matches({minSummons=2},{p=player},target,3,1))
math.abs=function(v)return v<0 and -v or v end
do
    local old=libs["mod.class.ai.View"].visible
    local friendly={}
    libs["mod.class.ai.View"].visible=function()return friendly end
    local rule={minAdjacentFoes=2,maxAdjacentAllies=0}
    local function test(y)
        local z={p={x=4,y=4},enemies={{actor={x=3,y=4}},{actor={x=5,y=y}}}}
        return match.matches(rule,z,target,1,3)
    end
    assert(test(3) and not test(2))
    friendly={{x=4,y=3}}
    assert(not test(3))
    friendly={{x=5,y=5,hostile=true},{x=4,y=6}}
    assert(test(3))
    libs["mod.class.ai.View"].visible=old
end
do
    local old=player.knowTalent
    local sight=libs["mod.class.ai.View"].visible
    local tg={type="ball",radius=2,range=0,selffire=false}
    player.talents_def.T_SPIN={target=true}
    function player:knowTalent(id)return id=="T_SPIN" end
    function player:getTalentTarget()return tg end
    local function spin(dist)
        occupant=dist and {x=player.x+dist,y=player.y,getName=function()return "friend" end}
        libs["mod.class.ai.View"].visible=function()return occupant and {occupant} or {} end
        local function use(p,id,a)assert(id=="T_SPIN" and p==a) trace.actions=trace.actions+1 return true end
        local before=trace.actions
        encounter.decide(player,{}, {cost={}},target,{{actor=target}},.9,use,
            {rules={{skill="T_SPIN",self=true,avoidFriends=true,radius=1}}},0)
        return trace.actions>before
    end
    assert(spin() and spin(3) and not spin(1) and not spin(2),"actual self-centred blast radius")
    tg.selffire=true
    assert(not spin(),"self damage")
    player.knowTalent,libs["mod.class.ai.View"].visible,occupant=old,sight,nil
end
math.sqrt=function(v)assert(v==4)return 2 end
table=table or {}
table.remove=function(t,i)local v=t[i] for j=i,#t do t[j]=t[j+1] end return v end
player.x,player.y,player.life,player.max_life,player.die_at=4,0,100,100,0
local shot={projectile=true,x=4,y=2}
local incoming=true
local foe=false
function player:spotHostiles()
    if foe then return {{actor=target},shot} end
    return incoming and {shot} or {}
end
function player:canMove(x,y)return x==5 end
function player:hasEffect()return false end
function player:attr()return false end
local moves=0
function player:attackOrMoveDir(d)assert(d==6)moves=moves+1 end
setmetatable(grid,{__call=function(m,x,y,layer)
    assert(grid.seens(x,y),"unseen tile")
    if layer==m.TERRAIN then return {} end
    if layer==m.TRAP and x==hazard then return {knownBy=function()return true end} end
end})
local function evade()
    return policy.decide(player,{task="fight",evadeShots=true},{level=game.level})
end
hazard=5
assert(evade()=="projectile" and moves==0,"do not step onto trap")
hazard=nil
light=4
assert(evade()=="projectile" and moves==0,"do not evade in fog")
light=5
player.life=79
assert(evade()=="projectile" and moves==0,"no evasion at low health")
player.life=41
assert(evade()=="low-life" and moves==0,"preserve emergency stop")
player.life=100
foe=true
assert(evade()=="enemy" and moves==0,"new threat")
foe=false
incoming=false
assert(evade()=="clear" and moves==0,"stale missile")
incoming=true
assert(evade()==nil and moves==1 and trace.verb=="sidestep","one lateral step")
do
    local prev,oldUse=player.knowTalent,player.useTalent
    local t={mode="activated",no_energy=true}
    player.talents_def.T_WARD=t
    function player:knowTalent(id)return id=="T_WARD" end
    local casts=0
    function player:useTalent(id,a,b,c,who)
        assert(who==self and id=="T_WARD")
        casts=casts+1
        return true
    end
    local r={label="ward",skill="T_WARD",self=true,onProjectile=true}
    local cmd={task="fight",evadeShots=true,plan={name="guard",rules={r}}}
    local function check(s)
        return policy.decide(player,cmd,s or {level=game.level,cost={}})
    end
    hazard=5
    assert(check()=="projectile" and casts==0 and moves==1)
    hazard=nil
    t.no_energy=false
    assert(check()==nil and casts==0 and moves==2)
    t.no_energy=true
    r.disabled=true
    assert(check()==nil and casts==0 and moves==3)
    r.disabled=nil
    local batch={level=game.level,cost={}}
    assert(check(batch)==nil and casts==1 and moves==3)
    foe=true
    assert(check(batch)=="enemy" and moves==3)
    foe=false
    assert(check(batch)==nil and casts==1 and moves==4)
    local normal={cost={}}
    encounter.decide(player,cmd,normal,target,{{actor=target}},1,function()error("guard in normal fight") end,cmd.plan,0)
    assert(casts==1)
    player.knowTalent,player.useTalent=prev,oldUse
    player.talents_def.T_WARD=nil
end
-- An ally behind a caster fighting one adjacent enemy in a corridor.
local pet={x=5,y=0,max_life=70,life=70,attr=function()return false end}
target.x,target.y=3,0
function player:reactionToward()return 1 end
function game:hasDialogUp()return false end
setmetatable(grid,{__call=function(m,x,y,layer)
    if layer==m.TERRAIN then return {} end
    if layer==m.ACTOR and x==5 then return pet end
    if layer==m.TRAP and x==hazard then return {knownBy=function()return true end} end
end})
local function exchange(extra)
    local foes={{actor=target}}
    if extra then foes[2]={actor=extra} end
    return libs["mod.class.ai.Position"].screen(player,target,foes,{{actor=pet}})
end
assert(not exchange(),"do not displace a bystander")
pet.summoner=player
player.alchemy_golem=pet
assert(not exchange(),"do not displace the golem")
player.alchemy_golem=nil
pet.life=35
assert(not exchange(),"low summon life")
pet.life=70
hazard=5
assert(not exchange(),"trap")
hazard=nil
assert(not exchange(guard),"second enemy")
function player:attackOrMoveDir(d)assert(d==6)trace.actions=trace.actions+1 end
assert(exchange()==6 and trace.verb=="screen","swap with a healthy summon")
do
    local bounds,move=grid.isBound,player.attackOrMoveDir
    function grid:isBound(x,y)return bounds(self,x,y) or (x==5 and y==1) end
    function player:attackOrMoveDir(d)assert(d==3)trace.actions=trace.actions+1 end
    pet.y=1
    assert(exchange()==3,"a healthy rear diagonal can screen")
    target.y=1
    assert(not exchange(),"sideways swap offers no retreat")
    target.y=0
    light=4
    assert(not exchange(),"unseen landing")
    light,pet.y=5,0
    grid.isBound,player.attackOrMoveDir=bounds,move
end
do
    local retreat=libs["mod.class.ai.Position"].retreat
    local original=game.level.map
    local tile={}
    game.level.map=setmetatable({isBound=grid.isBound,seens=grid.seens,w=grid.w,TERRAIN=grid.TERRAIN,
                                 ACTOR=grid.ACTOR,TRAP=grid.TRAP},{__call=function(m,x,y,layer)
        if layer==m.TERRAIN then return tile end
    end})
    local p={x=4,y=0}
    function p:canMove()return true end
    function p:attr(k)return self.disabled==k end
    function p:attackOrMoveDir(d)assert(d==6) if not self.failed then self.x=5 end end
    local foes={{actor=target}}
    tile.change_level=1
    assert(not retreat(p,target,foes),"avoid exits")
    tile.change_level=nil
    tile.name="unstable sand tunnel"
    assert(not retreat(p,target,foes),"avoid unstable sand")
    tile.name="floor"
    assert(not retreat(p,target,{foes[1],{actor={x=6,y=0}}}),"second attacker")
    p.disabled="confused"
    assert(not retreat(p,target,foes),"uncontrolled movement")
    p.disabled=nil
    p.failed=true
    assert(not retreat(p,target,foes),"failed move is not a retreat")
    p.failed=false
    assert(retreat(p,target,foes)==6 and p.x==5,"legal step")
    game.level.map=original
end
do
    local p={x=4,y=0,talents_def={T_GHOST_WALK={}}}
    function p:getTalentRange()return 5 end
    function p:knowTalent()return true end
    function p:isTalentCoolingDown()return self.cooling end
    function p:canMove(x,y)return x>=6 end
    function p:hasLOS(x,y)return not self.blocked end
    function p:attr(k)return self.disabled==k end
    function p:hasEffect()return false end
    local function choose(extra)
        local foes={{actor=target}}
        if extra then foes[2]={actor=extra} end
        return libs["mod.class.ai.Position"].ghostWalk(p,foes)
    end
    local old=light
    light=5
    assert(not choose(),"hidden")
    light=8
    assert(choose().x==8,"visible destination")
    hazard=8
    assert(choose().x==7,"trap")
    hazard=nil
    assert(not choose({x=10,y=0}),"approaches another threat")
    p.blocked=true
    assert(not choose(),"no line of sight")
    p.blocked=false
    p.cooling=true
    assert(not choose(),"cooldown")
    p.cooling=false
    p.disabled="encased_in_ice"
    assert(not choose(),"frozen")
    local tumble=libs["mod.class.ai.Position"].tumble
    local view=libs["mod.class.ai.View"]
    local prevCost=view.fixedCosts
    local foes={{actor=target}}
    p.talents_def.T_TUMBLE={no_energy=true}
    function p:hasHeavyArmor()return self.heavy end
    function view.fixedCosts(u,t)return nil,u.short end
    assert(not tumble(p,foes),"cannot roll when frozen")
    p.disabled="never_move"
    assert(not tumble(p,foes),"cannot roll when pinned")
    p.disabled=nil
    p.heavy=true
    assert(not tumble(p,foes),"heavy armour")
    p.heavy=false
    p.short="stamina"
    assert(not tumble(p,foes),"actual exhaustion cost")
    p.short=nil
    p.cooling=true
    assert(not tumble(p,foes),"cooldown")
    p.cooling=false
    local oldRange=p.getTalentRange
    function p:getTalentRange()return 2 end
    assert(tumble(p,foes).x==6,"range is computed from the actual talent")
    hazard=6
    assert(not tumble(p,foes),"no landing on an identified trap")
    hazard=nil
    light=5
    assert(not tumble(p,foes),"no hidden landing")
    light=8
    assert(not tumble(p,{{actor=target},{actor={x=9,y=0}}}),"no approach to a second foe")
    assert(not tumble(p,{}),"no target")
    p.talents_def.T_TUMBLE.no_energy=false
    assert(not tumble(p,foes),"instant rolls only")
    p.getTalentRange=oldRange
    view.fixedCosts=prevCost
    local ray=core.fov.line
    core.fov.line=function(x,y,tx,ty)
        return {step=function()x=x+1 return x,0 end}
    end
    function p:canSee(e)return not e.hidden end
    local aim=libs["mod.class.ai.Position"].coneAim
    local distant={x=10,y=0}
    assert(aim(p,distant,4).x==8,"cone stays inside real radius")
    light=6
    assert(aim(p,distant,4).x==6,"aim at last visible tile")
    light=4
    assert(not aim(p,distant,4),"no visible direction")
    light=9
    distant.hidden=true
    assert(not aim(p,distant,4),"target invisible")
    local position=libs["mod.class.ai.Position"]
    local original=game.level.map
    local sight,trap,occupied=9,false,false
    local obstacle={does_block_move=true,block_sight=false}
    local world={w=9,TERRAIN=1,TRAP=2,ACTOR=3}
    function world:isBound(x,y)return x>=0 and x<9 and (y==0 or y==1) end
    function world.seens(x,y)return x<=sight end
    setmetatable(world,{__call=function(m,x,y,layer)
        assert(world.seens(x,y),"no inspection through fog")
        if layer==1 then return y==0 and x==3 and obstacle or {} end
        if layer==2 and trap and y==1 then return {knownBy=function()return true end} end
        if layer==3 and occupied and y==1 then return {} end
    end})
    game.level.map=world
    local e={x=7,y=0}
    local pawn={x=2,y=0}
    function pawn:attr(k)return k==self.disabled end
    function pawn:canMove(x,y)return not (x==3 and y==0) end
    function pawn:canSee()return true end
    function pawn:attackOrMoveDir(d)self.moved=d trace.actions=trace.actions+1 end
    local function advance()
        return position.firingStep(pawn,e,{{actor=e}},8)
    end
    core.fov.line=function(x,y,tx,ty)
        return {step=function()x=x+1 return x,x==tx and ty or y end}
    end
    assert(position.terrainLine(world,2,0,e)==false,"transparent barrier")
    obstacle.pass_projectile=true
    assert(position.terrainLine(world,2,0,e),"explicit projectile passage")
    obstacle.pass_projectile=nil
    assert(position.terrainLine(world,2,1,e),"clear side")
    sight=2
    assert(position.terrainLine(world,2,0,e)==nil and not advance(),"unseen intervening tile")
    sight=9
    trap=true
    assert(not advance(),"avoid a trapped side passage")
    trap,occupied=false,true
    assert(not advance(),"no friendly displacement")
    occupied=false
    pawn.disabled="never_move"
    assert(not advance(),"immobile")
    pawn.disabled=nil
    assert(advance() and pawn.moved<=3,"step into firing position")
    game.level.map=original
    core.fov.line=ray
    light=old
end
do
    -- Control exactly what was seen, including an opening initially seen as
    -- a tunnel and another that appeared after its wall was observed.
    local nav=assert(loadfile("overhaul/ai/lua/Passage.lua"))()
    local c={wall="sandwall",tunnel="unstable sand tunnel",guides={},wait=4}
    local layer={[1]="sand",[2]=c.tunnel,[3]="exit"}
    local m={w=5,h=3,TERRAIN=1,TRAP=2,ACTOR=3}
    function m:isBound(x,y)return x>=0 and y>=0 and x<5 and y<3 end
    function m.seens(x,y)return y==1 and x>0 and x<4 end
    function m:getObject()end
    setmetatable(m,{__call=function(_,x,y,k)
        assert(m.seens(x,y),"queried hidden cell")
        if k==1 then return {name=layer[x],does_block_move=layer[x]==c.wall,change_level=x==3 and 1} end
    end})
    libs["mod.class.ai.View"].clean=function(str)return str end
    local pilot={x=1,y=1,life=100,max_life=100}
    local state={cost={},loot={}}
    function pilot:canMove(x,y)return true end
    function pilot:waitTurn()self.moved=5 end
    function pilot:attackOrMoveDir(d)self.moved=d end
    game={turn=1,level={map=m}}
    function trace.event()end
    nav.advance(pilot,c,state)
    assert(pilot.moved==5,"unknown freshness")
    layer[2]=c.wall
    game.turn=10
    nav.advance(pilot,c,state)
    layer[2]=c.tunnel
    game.turn=21
    pilot.life=90
    assert(nav.advance(pilot,c,state)=="passage-risk","insufficient health")
    pilot.life=100
    nav.advance(pilot,c,state)
    assert(pilot.moved==6,"recent opening")
    pilot.x=2
    game.turn=31
    local near={{actor={x=4,y=1}}}
    assert(not nav.evacuate(pilot,c,state,near) and pilot.moved==4,"dry escape")
    layer[1]=c.wall
    assert(nav.evacuate(pilot,c,state,near)=="passage-risk","do not close on a threat")
    layer[1]="sand"
    nav.advance(pilot,c,state)
    assert(pilot.moved==6,"dry destination")
    pilot.x=3
    assert(nav.advance(pilot,c,state)=="passage-exit","exit is not clearance")
    game.turn=195
    pilot.x=1
    nav.advance(pilot,c,state)
    assert(pilot.moved==5,"old opening")
end
'''
    path=qa.OUT/"decision.lua"
    path.write_text(body,encoding="utf8")
    subprocess.run([WORK/"build/minilua.exe",path],cwd=ROOT,check=True)
    qa.save_report("rules",dict(shortConfusion=True,cleanse=True,waitLimit=True,comboLimit=True,bowRange=True,
                              stopLowLife=True,stopSurrounded=True,stopBoss=True,invalidLimits=5,
                              targetChoices=10,invalidPriorityLists=6,bossPressureChecks=6,frontierChecks=7,
                              activePoolChecks=13,invalidRestSettings=6,golemChecks=10,invalidGemCounts=4,
                              shieldChecks=11,invalidReflect=3,targetExclusions=4,invalidExclusions=5,evadeShots=7,projectileGuards=11,
                              capChecks=3,coneChecks=2,terrainChecks=8,invalidTerrain=5,summonChecks=3,screenChecks=9,retreatChecks=6,passageChecks=8,
                              distanceChecks=2,loadRecoveryChecks=14,tumbleChecks=11))


if __name__=="__main__":
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    run()
