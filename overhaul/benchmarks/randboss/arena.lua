-- Disposable full-visibility scene. No changes to normal saves or the gameplay loop.
-- GPL-3.0-or-later
local NPC = require "mod.class.NPC"
local Faction = require "engine.Faction"
local Map = require "engine.Map"
local now = core.game.benchClock or core.game.getTime
local stats = core.game.benchStats or function() return 0,0,0,0,0,0,0,0,0 end
local function emit(...)
    print("@@ARENA", ...)
end
local function flush(...) emit(...) stats() end

-- Runtime test closures are deliberately installed AFTER a fixture is loaded.
local function installSpectator(g,p,checkpoint)
    -- Rank > 3 deaths award the player XP even when somebody else makes the kill.
    p.gainExp=function() end
    -- An artifact dropped by a dying boss can grant lore to the spectator.
    local learn=checkpoint and require("mod.class.interface.PartyLore").learnLore or g.party.learnLore
    g.party.learnLore=function(self,id,nopopup,silent,nostop,...)
        return learn(self,id,true,silent,true,...)
    end
    p.act=function(self) self:useEnergy() end
    p.playerFOV=function() end
    g.updateFOV=function() end
end

local function registerFactions(n)
    local factions={}
    for i=1,n do
        factions[i]=Faction:add{name="Arena "..i, short_name="arena-"..i}
        for j=1,i-1 do Faction:setInitialReaction(factions[i],factions[j],-100,true) end
    end
    return factions
end

-- Restore the historical full-view spectator camera. The normal save
-- loader recreates FOV around the isolated observer, so this must run
-- again AFTER loading the fixture, before the RNG/timing boundary.
local function revealArena(g)
    local m=g.level.map
    local cx,cy=math.floor(m.w/2),math.floor(m.h/2)
    local left,top=cx-15,cy-9
    m:liteAll(left-1,top-1,32,20)
    m:seeAll(left-1,top-1,32,20,1)
    m:rememberAll(left-1,top-1,32,20)
    m:centerViewAround(cx,cy)
    m:redisplay()
    m.changed=true
end
local function lockArenaView(g,checkpoint)
    local m=g.level.map
    local center=checkpoint and require("engine.Map").centerViewAround or m.centerViewAround
    local cx,cy=math.floor(m.w/2),math.floor(m.h/2)
    -- Loading schedules player-centric UI camera adjustments. A spectator
    -- benchmark must keep the arena camera fixed, not follow the booth.
    m.centerViewAround=function(self) return center(self,cx,cy) end
    m.moveViewSurround=function() return 0,0 end
    m.setScroll=function(self) return center(self,cx,cy) end
    revealArena(g)
end
local function arenaView(g)
    local m=g.level.map
    local cx,cy=math.floor(m.w/2),math.floor(m.h/2)
    local seen,inside=0,0
    for x=cx-15,cx+14 do
        for y=cy-9,cy+8 do
            if m.seens(x,y) then seen=seen+1 end
            if x>=m.mx and x<m.mx+m.viewport.mwidth and y>=m.my and y<m.my+m.viewport.mheight then inside=inside+1 end
        end
    end
    return seen,inside,m.mx,m.my,m.viewport.mwidth,m.viewport.mheight
end

-- Balanced pressure fixtures are deliberately separate from the historical
-- random roster. Use the same set that the native random-boss selector can
-- pick, including installed DLC descriptors and rare eligible classes.
local function balancedClasses(n)
    local classes,excluded,seen={},{},{}
    local Birther=require "engine.Birther"
    for _,desc in ipairs(Birther.birth_descriptor_def.subclass) do
        local name=assert(desc.name)
        assert(not seen[name],"duplicate subclass descriptor: "..name)
        seen[name]=true
        if desc.not_on_random_boss then excluded[#excluded+1]=name
        else classes[#classes+1]=name end
    end
    table.sort(classes)
    table.sort(excluded)
    assert(#classes>0 and n>=#classes,"balanced roster is smaller than eligible classes")
    local planned,counts={},{}
    for i=1,n do
        local name=classes[((i-1)%#classes)+1]
        planned[i]=name
        counts[name]=(counts[name] or 0)+1
    end
    -- Shuffle the equal-count roster before generation; the arena uses a
    -- separately shuffled fixed grid, rather than placing a class in a block.
    for i=#planned,2,-1 do
        local j=rng.range(1,i)
        planned[i],planned[j]=planned[j],planned[i]
    end
    return planned,classes,excluded,counts
end

local function populate(n,seed,fixture,options)
    local g, p, z, level = game, game.player, game.zone, game.level
    local m = level.map
    local cx,cy = math.floor(m.w/2), math.floor(m.h/2)
    local left,top = cx-15,cy-9
    -- Isolate the original player, using the normal in-game camera as spectator.
    for i=#level.e_array,1,-1 do
        local e=level.e_array[i]
        if e~=p then level:removeEntity(e,true) end
    end
    level.last_iteration=nil
    for i=#m.effects,1,-1 do m:removeEffect(m.effects[i]) end
    for _,e in ipairs(m.particles) do e:dieDisplay() end
    m.particles,m.particles_todel={},{}
    for k in pairs(m.z_particles) do m.z_particles[k]={} end
    local wall=z:makeEntityByName(level,"terrain","WALL")
    local floor=z:makeEntityByName(level,"terrain","FLOOR")
    assert(wall and floor and left>=2 and top>=4)
    local spots={}
    for x=left-2,left+31 do
        for y=top-4,top+19 do
            local inside=x>=left and x<left+30 and y>=top and y<top+18
            local booth=x==cx and y==top-2
            m(x,y,Map.TRAP,nil)
            while m:getObject(x,y,1) do m:removeObject(x,y,1) end
            m(x,y,Map.TERRAIN,(inside or booth) and floor or wall)
            if inside then spots[#spots+1]={x,y} end
        end
    end
    p:move(cx,top-2,true)
    p.invulnerable=1
    if not fixture then installSpectator(g,p) end
    revealArena(g)
    z.base_level=50
    z.min_material_level,z.max_material_level=4,5
    local adjust=z.actor_adjust_level
    z.actor_adjust_level=function() return 50 end
    local templates=NPC:loadList("/data/general/npcs/humanoid_random_boss.lua")
    local bases={}
    for _,k in ipairs{"HUMAN","HALFLING","DWARF","THALORE","SHALORE","OGRE"} do
        bases[#bases+1]=assert(templates["NPC_HUMANOID_"..k])
    end
    rng.seed(seed)
    for i=#spots,2,-1 do
        local j=rng.range(1,i)
        spots[i],spots[j]=spots[j],spots[i]
    end
    local plan,classes,excluded,planned_counts
    local bonus=options and options.hp_bonus or 0
    local balanced=options and options.balanced_classes
    assert(type(bonus)=="number" and bonus>=0 and bonus%1==0,"invalid fixture HP bonus")
    local stress
    if balanced or bonus>0 then
        stress={balanced=balanced and true or false,hp_bonus=bonus,roster={}}
        if balanced then
            plan,classes,excluded,planned_counts=balancedClasses(n)
            stress.eligible,stress.excluded,stress.counts=classes,excluded,planned_counts
        end
    end
    local factions,roster=registerFactions(n),{}
    flush("START",n,seed,g.w,g.h,m.w,m.h,m.tile_w,m.tile_h,p.x,p.y)
    emit("SETTINGS",config.settings.particles_density,config.settings.display_fps)
    emit("RENDERER",core.game.benchRenderer and core.game.benchRenderer() or "unprofiled")
    local gen=now()
    local diversity,skills={},0
    local pos=0
    for i=1,n do
        resolvers.current_level=50
        local base=rng.table(bases)
        local elite={level=50,nb_rares=0}
        if plan then
            -- force_classes are applied before the native random selection;
            -- Lua's numeric zero is truthy, preventing extra random classes.
            elite.nb_classes=0
            elite.force_classes={plan[i]}
        end
        local b=g.state:entityFilterPost(z,level,"actor",base,{random_elite=elite})
        b.faction=factions[i]
        b.level_range={50,50}
        b=z:finishEntity(level,"actor",b)
        b.max_level=50
        b.faction=factions[i]
        repeat pos=pos+1 until not m(spots[pos][1],spots[pos][2],Map.ACTOR)
        z:addEntity(level,b,"actor",spots[pos][1],spots[pos][2])
        b:resetToFull()
        local cls=assert(b.descriptor.classes[1])
        assert(b.randboss and b.level==50 and b.rank==3.2 and #b.descriptor.classes==1 and not b.dead,b.name.." "..b.level.." "..b.rank)
        if plan then assert(cls==plan[i],"forced class mismatch: "..tostring(cls).." expected "..plan[i]) end
        roster[i]=b
        if fixture then b.arena_slot=i end
        diversity[cls]=true
        local nt=0
        for tid in pairs(b.talents) do if b:getTalentFromId(tid).mode=="activated" then nt=nt+1 end end
        skills=skills+nt
        emit("BOSS",i,b.uid,cls,b.subtype,b.x,b.y,b.level,b.rank,b.max_life,nt,b.ai)
        if i%32==0 then flush("SPAWN",i,now()-gen) end
    end
    z.actor_adjust_level=adjust
    local elapsed=now()-gen
    local pairs_checked=0
    for _,a in ipairs(roster) do
        assert(level:hasEntity(a) and m(a.x,a.y,Map.ACTOR)==a)
        for _,b in ipairs(roster) do
            if a~=b then assert(a:reactionToward(b)<0) pairs_checked=pairs_checked+1 end
        end
    end
    local classes=0
    for _ in pairs(diversity) do classes=classes+1 end
    if stress then
        local actual={}
        for i,b in ipairs(roster) do
            -- Native ActorLife stores actual max_life and life directly; the
            -- normal Actor level-up and permanent bonuses use this same field.
            -- Add once only after every boss and its birth summons exist.
            local cls=b.descriptor.classes[1]
            local old_life,old_max=b.life,b.max_life
            b.max_life=old_max+bonus
            b.life=old_life+bonus
            assert(b.max_life>=bonus and b.life>=bonus and b.life<=b.max_life,"invalid pressure health")
            stress.roster[i]={slot=i,class=cls,race=b.subtype,x=b.x,y=b.y,
                life_before=old_life,max_before=old_max,life=b.life,max_life=b.max_life}
            actual[cls]=(actual[cls] or 0)+1
        end
        if plan then
            for name,count in pairs(planned_counts) do
                assert(actual[name]==count,"wrong count for "..name)
            end
            assert(classes==#stress.eligible,"missing eligible boss class")
        else stress.counts=actual end
    end
    m:centerViewAround(cx,cy)
    flush("READY",n,classes,skills,pairs_checked,elapsed,m.viewport.mwidth,m.viewport.mheight,#level.e_array)
    return roster,stress
end

local function screen(label)
    local img=game:takeScreenshot()
    if not img then return end
    fs.mkdir("/screenshots")
    local file=assert(fs.open("/screenshots/"..label..".png","w"))
    file:write(img)
    file:close()
end

local function run(n,rounds,seed,mode)
    local g=game
    local level=g.level
    local tick,display=g.tick,g.display
    local active,done,capturing=false,false,false
    local roster,prof,beginTurn,lastFrame,runStart,base,lastRound
    local frames,steps={},{}
    local skip,skippedGap=0,false
    local start=now()
    core.game.forbidIdleMode(true)
    local function exclude(before,t)
        local after={stats()}
        if base then
            for i=1,7 do base[i]=base[i]+after[i]-before[i] end
        end
        skip=skip+now()-t
    end
    local function snapshot(name)
        local before={stats()}
        local t=now()
        capturing=true
        screen(name)
        capturing=false
        exclude(before,t)
        skippedGap=true
    end
    local function report(round)
        local alive,actors,proj=0,0,0
        for _,a in ipairs(roster) do
            if not a.dead and level:hasEntity(a) then
                assert(a.level==50)
                alive=alive+1
            end
        end
        for _,e in ipairs(level.e_array) do
            if e.__is_actor then actors=actors+1 elseif e.__CLASSNAME=="mod.class.Projectile" then proj=proj+1 end
        end
        local t=now()
        local s={stats()}
        emit("ROUND",round,alive,actors,proj,#level.map.particles,#frames,t-runStart-skip,s[1]-base[1],s[2]-base[2],s[3]-base[3],math.floor(collectgarbage("count")))
        emit("WORKERS",round,s[4]-base[4],s[5]-base[5],s[6]-base[6],s[7]-base[7],s[8],s[9])
        prof:report(round)
        exclude(s,t)
    end
    local function finish()
        local stop=now()
        local swap,main,process=stats()
        active,done=false,true
        g.paused=true
        g.tick=tick
        g.display=display
        prof:peaks(beginTurn)
        for i,v in ipairs(frames) do emit("FRAME",i,unpack(v)) end
        for i,v in ipairs(steps) do emit("STEP",i,unpack(v)) end
        emit("SUMMARY",stop-runStart-skip,swap-base[1],main-base[2],process-base[3],skip,#frames,#steps)
        screen("end")
        flush("DONE",g.turn-beginTurn)
    end
    local function startBattle()
        local setup=assert(loadfile("/bootstrap/profile.lua"))()
        prof=setup(mode)
        snapshot("start")
        beginTurn=g.turn
        lastRound=0
        g.paused=false
        skip,skippedGap=0,false
        active=true
        base={stats()}
        runStart=now()
        core.game.requestNextTick()
    end
    g.display=function(self,nb)
        if done or capturing then return display(self,nb) end
        if not active then
            display(self,nb)
            if now()-start<1600 then return end
            local ok,err=xpcall(function()
                if not roster then
                    roster=populate(n,seed)
                    start=now()
                else
                    startBattle()
                end
            end,debug.traceback)
            if not ok then done=true flush("FAIL",err) end
            return
        end
        local t=now()
        prof:scope("render",display,self,nb)
        local spent=now()-t
        frames[#frames+1]={g.turn-beginTurn,spent,lastFrame and not skippedGap and t-lastFrame or 0,nb}
        lastFrame=t
        skippedGap=false
    end
    g.tick=function(self)
        if not active then return tick(self) end
        local t=now()
        prof:scope("simulation",tick,self)
        local dt=now()-t
        local moved=g.turn-beginTurn
        steps[#steps+1]={moved,dt}
        if g.level~=level or #steps>rounds*15+10 or #g.dialogs>0 then
            local d=g.dialogs[1] or {}
            done=true active=false self.paused=true flush("FAIL","battle interrupted at "..moved.." dialogs "..#g.dialogs,d.__CLASSNAME,d.title)
            return true
        end
        local round=math.floor(moved/10)
        if round>lastRound then
            lastRound=round
            report(round)
            if round>=rounds then finish() return true end
            if round==3 or round==math.floor(rounds*.6) then snapshot("turn-"..round) end
        end
        self.paused=false
        return false
    end
end
return run, {populate=populate, installSpectator=installSpectator, registerFactions=registerFactions, revealArena=revealArena, arenaView=arenaView, lockArenaView=lockArenaView}
