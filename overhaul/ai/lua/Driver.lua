local B=require "mod.class.ai.Birth"
local V=require "mod.class.ai.View"
local T=require "mod.class.ai.Trace"
local P=require "mod.class.ai.Policy"
local Patrol=require "mod.class.ai.Patrol"
local A=core.ai
local D={rev=0,reason="ready",last=-1000,active=0,batchActions=0,thinking=0,changed=true}
local start=A.now()
-- Length-prefixed primitives. The controller never sends executable Lua.
local function decode(buf)
    local i=1
    local function read(depth)
        assert(depth<32)
        local tag=buf:sub(i,i)
        local j=assert(buf:find(":",i+1,true))
        local n=assert(tonumber(buf:sub(i+1,j-1)))
        i=j+1
        if tag=="[" or tag=="{" then
            local t={}
            for k=1,n do
                local key=tag=="[" and k or read(depth+1)
                t[key]=read(depth+1)
            end
            return t
        end
        local s=buf:sub(i,i+n-1)
        i=i+n
        if tag=="n" then return tonumber(s) end
        if tag=="b" then return s=="1" end
        return s
    end
    return read(0)
end
local function saving() return savefile_pipe.saving or #savefile_pipe.pipe>0 end
local function activeDialog(g,p)
    local d=g.dialogs[#g.dialogs]
    return d and not (p.running and p.running.dialog==d or p.resting and p.resting.dialog==d)
end
local function phase(g)
    if A.birth then return "birth" end
    if not g.level or g.creating_player then return "loading" end
    if saving() then return "saving" end
    if D.job then return "running" end
    if activeDialog(g,g.player) then return "dialog" end
    if not g.paused or g:onTickEndExists() then return "settling" end
    return "ready"
end
local function snapshot(g,detail,map)
    local p=g.player
    local now=A.now()
    local elapsed=now-start
    local active=D.active+(D.job and now-D.job.at or 0)
    local r={phase=phase(g),reason=D.reason,rev=D.rev,turn=g.turn,actions=T.actions,castReceipt=A.castReceipt,
        ticks=T.ticks,ms=elapsed,activeMs=active,waitingMs=elapsed-active,
        decisionMs=D.thinking+(D.thinkAt and now-D.thinkAt or 0),
        batchActions=D.batchActions+(D.job and T.actions-D.job.start or 0),
        recording=T.enabled,fast=not not A.fastRun,show=not not D.show,
        task=D.job and D.job.c.task,lines=T.lines,cost=D.job and D.job.cost or D.cost,
        lastDanger=D.lastDanger}
    if detail then r.saveTiming=A.lastSave end
    if A.birth then
        if detail then r.options=B.options(A.birth) end
    elseif p and p.x and g.level and g.zone then
        r.zone=g.zone.short_name
        if r.zone=="ambush" and Patrol.battle then r.patrolBattle=true
        elseif r.zone~="ambush" and not g:onTickEndExists() then Patrol.battle=nil end
        r.depth=g.level.level
        r.player=V.profile(p,detail,false)
        r.winner=p.winner
        r.visible=V.visible(p)
        if detail then
            r.quests=V.quests(p)
            -- Only surface legal candidate tiles on explicit observation.
            -- The public enemy list, not the map actor list, drives spacing.
            if r.phase=="ready" and #r.visible>0 and r.player.skills then
                local foes={}
                for _,v in ipairs(r.visible) do
                    if v.hostile then foes[#foes+1]={actor=v} end
                end
                if #foes>0 then
                    local pos=require "mod.class.ai.Position"
                    for _,t in ipairs(r.player.skills) do
                        local fn=t.id=="T_GHOST_WALK" and pos.ghostWalk or t.id=="T_TUMBLE" and pos.tumble
                        if fn and not t.short and not t.blocked and t.cooldown==0 then
                            local spot=fn(p,foes)
                            if spot then t.landing={x=spot.x,y=spot.y} end
                        end
                    end
                end
            end
        end
        if map then r.map=V.terrain(p) end
    end
    if p and activeDialog(g,p) then r.dialog=V.dialog() end
    return r
end
local function state(g,full)
    local at=A.now()
    local s=snapshot(g,full,full or D.mapTime==nil or D.job and A.now()-D.mapTime>=450)
    if s.map then D.mapTime=A.now() end
    A.emit({state=s})
    A.flush()
    D.last=A.now()
    local cost=D.job and D.job.cost
    if cost then cost.snapshot=cost.snapshot+D.last-at end
    D.changed=false
    D.phase=s.phase
end
local function halt(g,why)
    T.decision=nil
    local job=D.job
    if job then
        D.cost=job.cost
        D.cost.ms=A.now()-job.at
        D.cost.actions=T.actions-job.start
        D.active=D.active+(A.now()-job.at)
        D.batchActions=D.batchActions+T.actions-job.start
        D.previous=job.c
        if job.c.task=="sequence" then D.previousIndex=job.index end
        D.job=nil
        if g.player.running then g.player:runStop() end
        if g.player.resting then g.player:restStop() end
        if why=="low-life" then
            local p=g.player
            local limit=job.c.danger or .45
            D.lastDanger={at=T.actions,turn=g.turn,hp=p.life,maxhp=p.max_life,dieAt=p.die_at,
                limit=limit,threshold=p.die_at+(p.max_life-p.die_at)*limit}
            D.cost.danger=D.lastDanger
            D.settle=true
        end
        T.event("stop",{reason=why,steps=T.actions-job.start,ms=A.now()-job.at,cost=D.cost})
    end
    A.fastRun=false
    A.sweep,A.swept,A.deferVaults=nil,nil,nil
    A.profile=nil
    A.fast(false)
    D.reason=why
    D.rev=D.rev+1
    D.changed=true
    T.verb=nil
    Patrol.set(nil)
end
local function begin(g,c,single)
    assert(phase(g)=="ready","Not ready for a batch")
    assert(not T.error,T.error)
    Patrol.set(c.patrol)
    local prev=D.previous
    local index=prev==c and D.previousIndex or 1
    D.job={start=T.actions,at=A.now(),limit=single and 1 or math.min(c.limit or 2000,100000),
        c=c,level=g.level,visits={},loot={},index=index or 1,miss=0,health=g.player.life,cap=g.player.max_life,
        cost={logic=0,vision=0,policy=0,snapshot=0}}
    D.reason="executing"
    A.sweep,A.swept=c.task=="floor",false
    A.deferVaults=A.sweep and c.deferVaults==true
    if c.profile then
        A.profile={base=0,other=0,player=0,npcVision=0,npcAI=0,nbase=0,nact=0,verify=c.verify,checks=0}
        D.job.cost.detail=A.profile
    end
    A.fastRun=not D.show
    A.fast(A.fastRun)
    T.event("start",{task=c.task,limit=D.job.limit,plan=c.bossPlan and c.bossPlan.name,normal=c.plan and c.plan.name})
end
local function unsafeGrowth(g,p)
    if g.level and g.level.map and p.x and (g.zone.no_autoexplore or g.level.no_autoexplore) then
        local m=g.level.map
        local grid=m(p.x,p.y,m.TERRAIN)
        if grid and V.clean(grid.name):lower()=="unstable sand tunnel" then return true,"passage-risk" end
    end
    if p.dead or g.target_mode or p.no_inventory_access or p:attr("blind") or p:attr("confused")
        or (p:attr("sleep") and not p:attr("lucid_dreamer")) or p:attr("no_equipment_changes")
        or (p.air and (p.air_regen<0 or p.is_suffocating and p.air<p.max_air)) then return true end
    local seen=p:spotHostiles()
    for _,entry in ipairs(seen) do if not entry.projectile then return true end end
    if #seen>0 then return true,"projectile" end
    return false
end
local function syncSeed(c)
    if c.syncSeed==nil then return end
    assert(type(c.syncSeed)=="number" and c.syncSeed>=0 and c.syncSeed<=2147483647
        and c.syncSeed==math.floor(c.syncSeed),"Bad simulation seed")
    -- Reset only on explicit paired orders, after loading and building the
    -- public snapshot. No RNG calls are made to inspect or rank the seed.
    assert(A.seedGame,"Rebuild the AI executable to enable seeded decisions")
    A.seedGame(c.syncSeed)
    -- Frame-driven ambient audio draws from SFMT. During an explicitly
    -- seeded command it must not move the simulation's draw cursor.
    D.measuringSeed=true
    if math.randomseed then math.randomseed(c.syncSeed) end
    T.event("sync-seed",{seed=c.syncSeed,verb=c.verb or c.task})
end
local function command(g,c)
    local cmd=c.cmd
    if cmd=="growth-state" then
        assert(g.player and g.level and not A.birth,"Enter a level first")
        local p=g.player
        local s={rev=D.rev,phase=phase(g),reason=D.reason,actions=T.actions,
                 zone=g.zone.short_name,depth=g.level.level}
        if s.phase=="ready" or s.phase=="dialog" then
            s.player=V.profile(p,true,false,true)
            s.unsafe,s.obstruction=unsafeGrowth(g,p)
            if c.fit and s.phase=="ready" then
                s.fit,s.sheet=require("mod.class.ai.Fitting").compare(p,s.player,c.fit)
            end
            if s.phase=="dialog" then s.dialog=V.dialog() end
        end
        return s
    end
    if cmd=="observe" or cmd=="inspect" then
        local result=snapshot(g,cmd=="inspect" or c.detail,c.map)
        if c.x and c.y and result.visible then
            for _,v in ipairs(result.visible) do
                if v.x==c.x and v.y==c.y then
                    local a=g.level.map(c.x,c.y,g.level.map.ACTOR)
                    result.target=v
                    result.target.effects=V.effects(a)
                    result.target.armor=a:combatArmor()
                    result.target.defense=a:combatDefense()
                end
            end
        end
        return result
    end
    -- Taking over is a stop request, including while the map is changing.
    assert(cmd=="pause" or cmd=="manual" or c.rev==D.rev,"stale state")
    if D.thinkAt then
        D.thinking=D.thinking+A.now()-D.thinkAt
        D.thinkAt=nil
    end
    D.rev=D.rev+1
    D.changed=true
    A.castReceipt=nil
    if cmd=="pause" then halt(g,"paused")
    elseif cmd=="show" then
        D.show=not not c.value
        A.fastRun=D.job and not D.show or false
        A.fast(A.fastRun)
    elseif cmd=="manual" then halt(g,"manual") D.previous=nil D.show=true
    elseif cmd=="record" then
        assert(not D.job,"Pause first")
        T.enabled=c.value~=false
    elseif cmd=="quit" and (A.birth or (__module_extra_info and __module_extra_info.ai_disposable)) then
        halt(g,"closed")
        D.quit=true
    elseif cmd=="birth-options" or cmd=="create" then
        local b=assert(A.birth,"Not in character creation")
        local options=B.select(b,c,cmd=="create")
        if not g.creating_player then A.birth=nil end
        D.reason=cmd
        return {rev=D.rev,options=options}
    elseif cmd=="save" or cmd=="quit" then
        assert(phase(g)=="ready" and not g.player.dead,"Wait until ready before saving")
        D.previous=nil
        A.lastSave,A.measureSave=nil,nil
        -- The save pipe performs a full collection before serialising the
        -- cloned game and world. Keep quit and unsolicited autosaves stock.
        if cmd=="save" then
            local mode=c.saveProbe or "shared"
            assert(mode=="stock" or mode=="batch" or mode=="shared","Unknown saving benchmark")
            A.measureSave={mode=mode,start=A.now(),block=mode=="stock" and 1 or 16,shared=mode=="shared",extraGC=0}
        end
        g:saveGame()
        D.reason="saved"
        D.quit=cmd=="quit"
    elseif cmd=="run" or cmd=="explore" then
        c.task=c.task or "explore"
        assert(({floor=true,explore=true,walk=true,wait=true,rest=true,fight=true,sequence=true})[c.task],"Unknown task")
        begin(g,c)
        syncSeed(c)
    elseif cmd=="resume" or cmd=="step" then
        if D.previous then begin(g,D.previous,cmd=="step")
        elseif cmd=="step" then P.act(g.player,{verb="wait"})
        else error("No previous batch") end
    elseif cmd=="patrol" then
        assert(phase(g)=="dialog","No patrol question")
        D.previous=nil
        D.reason="action"
        Patrol.answer(c.choice)
    elseif cmd=="act" then
        assert(phase(g)=="ready" or phase(g)=="dialog","Not accepting actions")
        Patrol.set(c.patrol)
        if c.growth then
            local p=g.player
            assert(phase(g)=="ready" and not unsafeGrowth(g,p) and p.life>=p.max_life*.92,"Growth interrupted")
        end
        D.previous=nil
        D.reason="action"
        syncSeed(c)
        -- A confused player can spend energy without performing the skill.
        -- Only the player's successful postUseTalent confirms this order.
        if c.verb=="skill" then A.castReceipt={skill=c.skill,confirmed=false} end
        if T.enabled and (c.verb=="skill" or c.verb=="use" or c.verb=="attack") then
            T.decision=T.seq+1
            local fromX,fromY=g.player.x,g.player.y
            local previous=T.lines[#T.lines]
            local ok,err=pcall(P.act,g.player,c)
            local landing
            if c.verb=="skill" and (c.skill=="T_TUMBLE" or c.skill=="T_GHOST_WALK") and c.x and c.y then
                local x,y=g.player.x,g.player.y
                landing={requestedX=c.x,requestedY=c.y,fromX=fromX,fromY=fromY,x=x,y=y,
                    moved=fromX~=x or fromY~=y,arrived=x==c.x and y==c.y}
                if not landing.arrived and previous~=T.lines[#T.lines] then landing.message=T.lines[#T.lines] end
            end
            T.event("order",{verb=c.verb,skill=c.skill,item=c.expect,ok=ok,x=fromX,y=fromY,
                castReceipt=A.castReceipt,
                tx=c.x,ty=c.y,targets=type(c.targets)=="table" and c.targets or nil,targetSelf=c.self or nil,landing=landing})
            T.decision=nil
            if not ok then error(err,0) end
        else P.act(g.player,c) end
    else error("Unsupported command") end
    return {accepted=true,rev=D.rev,phase=phase(g)}
end

local function drive(g)
    local p=g.player
    if A.birth and not g.creating_player then A.birth=nil end
    if not A.birth and p and p.x and g.level and not g.creating_player then
        if D.level~=g.level then
            D.level=g.level
            D.changed=true
            T.event("zone",{zone=g.zone.short_name,depth=g.level.level})
            T.pending=true
        end
        if T.pending and not saving() then
            T.pending=nil
            A.trace("profile",p)
            for _,e in ipairs(g.level.e_array) do if e~=p and e.__is_actor then A.trace("profile",e) end end
        end
        if D.lastAction~=T.actions or D.lastLevel~=g.level then
            D.lastAction,D.lastLevel=T.actions,g.level
            if not D.job then D.rev=D.rev+1 D.changed=true end
            D.needFov=true
        end
        if D.needFov and g.paused and p:enoughEnergy() and not p.dead then
            local at=A.now()
            g.level.map.clean_fov=true
            g:updateFOV()
            if D.job then D.job.cost.vision=D.job.cost.vision+A.now()-at end
            D.needFov=false
        end
    end
    if g.dialogs[#g.dialogs]~=D.top then
        D.top=g.dialogs[#g.dialogs]
        if not D.job then D.rev=D.rev+1 D.changed=true end
    end
    if not D.offline and (not D.job or T.ticks%4==0) then
        local wire=A.poll()
        if wire==false then D.offline=true halt(g,"disconnected")
        elseif wire then
            local c=decode(wire)
            local ok,r=pcall(command,g,c)
            T.verb=nil
            if not ok and not D.job then Patrol.set(nil) end
            D.top=g.dialogs[#g.dialogs]
            A.emit({reply=c.id,ok=ok,result=ok and r or nil,error=not ok and tostring(r) or nil,rev=D.rev})
            A.flush()
        end
    end
    if D.quit and not saving() and not g:onTickEndExists() then
        A.flush()
        core.game.exit_engine()
        return
    end
    local j=D.job
    if T.error and D.reason~=T.error then halt(g,T.error)
    elseif j then
        if p.winner then halt(g,"winner")
        elseif p.dead then halt(g,"death")
        elseif g.level~=j.level then halt(g,"zone-changed")
        elseif p.air and p.max_air and p.air<p.max_air*.92 and
            (p.is_suffocating or p.force_suffocate or p.air_regen<0 or p:hasEffect(p.EFF_SUFFOCATING))
            then halt(g,"air")
        elseif j.c.timeoutMs and A.now()-j.at>=j.c.timeoutMs then halt(g,"time-limit")
        elseif activeDialog(g,p) then
            local d=g.dialogs[#g.dialogs]
            if j.c.task=="floor" and j.c.pickup~=false and d.__CLASSNAME=="mod.dialogs.ShowPickupFloor" then
                local item
                for _,candidate in ipairs(d.list) do
                    if candidate.object and candidate.object.__ai_stored_by~=p.name then item=candidate break end
                end
                if item and j.lastItem==item.object then halt(g,"dialog")
                elseif item and not p.encumbered and (j.c.pickup==true or
                        p:getEncumbrance()+(item.encumberance or 0)<=p:getMaxEncumbrance() and
                        p:getEncumbrance()<p:getMaxEncumbrance()*.78) then
                    j.lastItem=item.object
                    d:use(item)
                else d.key:triggerVirtual("EXIT") end
            elseif j.c.task=="floor" and j.c.notices~=false and d.__CLASSNAME=="engine.ui.Dialog" then
                local shown=V.dialog()
                local text=shown.text or ""
                local notice=(shown.title=="Transmogrification Chest" and text:find("This chest is an extension",1,true)==1)
                    or (shown.title=="Rod of Recall" and text:find("You found a Rod of Recall",1,true)==1)
                    or (game.zone.short_name=="trollmire" and g.level.level==3 and shown.title=="Hidden treasure"
                        and text=="The way to the treasure is to the east. But beware, death probably awaits there.")
                if notice and #shown.buttons==1 and shown.buttons[1].text=="Close" and #shown.choices==0 then
                    P.act(p,{verb="button",index=shown.buttons[1].index})
                else halt(g,"dialog") end
            elseif j.c.notices~=false and (d.__CLASSNAME=="mod.dialogs.LorePopup" or
                d.__CLASSNAME=="mod.dialogs.QuestPopup" or
                (j.c.task=="floor" and (d.__CLASSNAME=="mod.dialogs.UnlockDialog" or
                d.__CLASSNAME=="engine.dialogs.Achievement"))) and d.key.virtuals.EXIT then
                d.key:triggerVirtual("EXIT")
            else halt(g,"dialog") end
        elseif g.target_mode then halt(g,"targeting")
        elseif T.actions-j.start>=j.limit then halt(g,"budget")
        elseif (p.life-p.die_at)<(j.c.danger or 0.45)*(p.max_life-p.die_at) then halt(g,"low-life")
        elseif g.paused and p:enoughEnergy() and not saving() and not g:onTickEndExists() then
            local before=T.actions
            local at=A.now()
            local why=P.decide(p,j.c,j)
            T.verb=nil
            j.cost.policy=j.cost.policy+A.now()-at
            if why then halt(g,why)
            else
                j.miss=T.actions==before and j.miss+1 or 0
                if j.miss>=5 then halt(g,"no-progress") end
            end
        end
    end
    local ph=phase(g)
    if ph=="ready" or ph=="dialog" or ph=="birth" then Patrol.set(nil) end
    if D.measuringSeed and (ph=="ready" or ph=="dialog" or ph=="birth") then
        D.measuringSeed=nil
        T.event("sync-result",{draws=A.draws(),phase=ph})
    end
    if D.settle and (ph=="ready" or ph=="dialog" or p.dead) then
        D.settle=nil
        local d=D.lastDanger
        d.readyHp,d.readyMax,d.readyTurn,d.phase=p.life,p.max_life,g.turn,ph
        T.event("danger-settled",d)
        D.changed=true
    end
    if D.changed or D.phase~=ph then
        -- Suppress redundant frames only in a short burst of control orders.
        -- Menus, manual control, show and the loading screen keep drawing.
        A.fast(A.fastRun,ph=="ready" and not D.show and not D.quit and not D.failed and
            not g.target_mode and (D.reason=="action" or D.reason=="budget" or D.reason=="floor-clear"))
    end
    if not D.thinkAt and (ph=="ready" or ph=="dialog" or ph=="birth") and D.reason~="manual" then D.thinkAt=A.now() end
    if not D.offline and (D.changed or D.phase~=ph or A.now()-D.last>=(D.job and 245 or 1000)) then
        state(g,D.changed or D.phase~=phase(g))
    end
end
local function oneTick(g)
    D.inside=true
    local before=g.turn
    local j=D.job
    local at=j and A.now()
    local ok,idle=pcall(g.stockTick,g)
    if j then j.cost.logic=j.cost.logic+A.now()-at end
    D.inside=false
    if not ok then error(idle) end
    if before~=g.turn then T.ticks=T.ticks+1 end
    local ok,why=pcall(drive,g)
    if not ok then
        -- runStop() can itself invoke a failing FOV callback. Disarm the
        -- fast loop before cleanup, so it cannot re-enter with a nil job
        -- and suppress the original fault or starve the command channel.
        A.fastRun=false
        D.measuringSeed=nil
        A.fast(false)
        local stopped,issue=pcall(halt,g,"error")
        if not stopped then
            D.job=nil
            A.sweep,A.swept,A.deferVaults,A.profile=nil,nil,nil,nil
            D.reason,D.rev,D.changed="error",D.rev+1,true
            T.verb,T.decision=nil,nil
            Patrol.set(nil)
            why=tostring(why).." (stop: "..tostring(issue)..")"
        end
        if D.failed~=tostring(why) then
            D.failed=tostring(why)
            print("[AI ERROR]",why)
            A.emit({fault=D.failed,rev=D.rev})
            A.flush()
        end
    end
    if D.job or D.quit or saving() or not g.paused or g:onTickEndExists() then return false end
    return idle
end
function D.tick(g)
    if not A.fastRun then return oneTick(g) end
    -- Bound SDL starvation, including on long running jobs. Keep all stock
    -- energy ticks, pause points, callbacks and command polling.
    local cmd=D.job.c
    local until_ms=A.now()+(cmd.sliceMs or 2)
    local idle
    for i=1,cmd.burst or 64 do
        idle=oneTick(g)
        if idle or not A.fastRun or not D.job or saving() or A.now()>=until_ms then break end
    end
    return idle
end
return D

