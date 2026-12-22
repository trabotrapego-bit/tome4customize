-- Declarative combat. Only evaluate rules against public, current observations.
local Match=require "mod.class.ai.Conditions"
local Position=require "mod.class.ai.Position"
local V=require "mod.class.ai.View"
local T=require "mod.class.ai.Trace"
local M={}
local function distance(a,b) return core.fov.distance(a.x,a.y,b.x,b.y) end
local function status(p)
    if p:hasEffect(p.EFF_FROZEN) then return "frozen" end
    if p:attr("blind") or p:attr("confused") then return "impaired" end
end

local inscriptions={
    ["@manasurge"]={"T_RUNE:_MANASURGE_"},
    ["@wild"]={"T_INFUSION:_WILD_"},
    ["@healing"]={"T_INFUSION:_HEALING_"},
    ["@shield"]={"T_RUNE:_SHIELDING_"},
    ["@regeneration"]={"T_INFUSION:_REGENERATION_"},
    ["@cleanse"]={"T_RUNE:_SHATTER_AFFLICTIONS_","T_INFUSION:_WILD_"}
}
local function canCleanse(p,tid)
    local t=p.talents_def[tid]
    local data=p:getInscriptionData(t.short_name)
    for id,eff in pairs(p.tmp) do
        local def=p.tempeffect_def[id]
        local sub=def and def.subtype or {}
        if def and def.status=="detrimental" and (id==p.EFF_FROZEN or id==p.EFF_CONFUSED or
                id==p.EFF_BLINDED or id==p.EFF_STUNNED or sub.confusion or sub.blind) then
            if tid:find("SHATTER_AFFLICTIONS",1,true) or (data and data.what and data.what[def.type]) then return true end
        end
    end
    return false
end

local function inscribe(p,kind,cast)
    for _,prefix in ipairs(inscriptions[kind]) do
        for slot=1,6 do
            local id=prefix..slot
            if p:knowTalent(id) and not p:isTalentCoolingDown(id) and
               (kind~="@cleanse" or canCleanse(p,id)) and cast(p,id,p) then return id end
        end
    end
end


local function companions(z)
    if z.allies then return z.allies end
    local out,m={},game.level.map
    for _,v in ipairs(V.visible(z.p)) do
        if not v.hostile then
            local a=m(v.x,v.y,m.ACTOR)
            if a then out[#out+1]={actor=a} end
        end
    end
    z.allies=out
    return out
end

local function nearby(z,a,r)
    local count=0
    for _,e in ipairs(z.enemies) do if distance(a,e.actor)<=r then count=count+1 end end
    return count
end

local function clearBlast(z,a,r,t)
    -- Self-centred techniques can explicitly spare the caster and still
    -- strike companions. Check their actual radius even with a smaller override.
    if a==z.p then
        local tg=t and t.target and z.p:getTalentTarget(t)
        if not tg or tg.type~="ball" or tg.selffire~=false or tg.range~=0 then return false end
        r=math.max(r,tg.radius or 0)
    end
    local function inside(b)
        return math.max(math.abs(b.x-a.x),math.abs(b.y-a.y))<=r
    end
    if a~=z.p and inside(z.p) then return false end
    for _,e in ipairs(companions(z)) do if inside(e.actor) then return false end end
    return true
end

-- Never simulate a projection to test a shot. Projecting can itself trigger
-- effects. Check the visible firing line once per target and observed turn.
local function clearLine(z,a,t,buffer)
    if not a or not t or not t.target or a==z.p then return false end
    local friends=companions(z)
    if #friends==0 then return true end
    local tg=z.p:getTalentTarget(t)
    if not tg or (tg.type~="bolt" and tg.type~="beam" and tg.type~="widebeam" and tg.type~="ball") or tg.force_max_range then return false end
    -- A fan of missiles aimed at a small area can cross the ally even
    -- when the blast centre is clear. Account for movement while in flight.
    local r=(tg.type=="widebeam" or tg.type=="ball") and (tg.radius or 1) or 0
    if buffer and (tg.type=="bolt" or tg.type=="ball") then
        r=r+math.ceil(distance(z.p,a)/math.max(1,tonumber(t.proj_speed) or 10))*buffer
    end
    z.lines=z.lines or {}
    if not z.lines[a] then
        z.lines[a]=Position.lineMargin(z.p,z.p.x,z.p.y,a,friends)
    end
    if z.lines[a]<=r then z.intercept=true return false end
    return true
end

local function score(which,a,d,n)
    if which=="weakest" then return a.life+(a.damage_shield_absorb or 0) end
    if which=="wounded" or which=="ally" then return a.life/math.max(1,a.max_life) end
    if which=="strongest" then return -a.max_life end
    if which=="boss" then return -(a.rank or 1) end
    if which=="farthest" then return -d end
    if which=="cluster" then return -n end
    return d
end

-- A cone originating at the caster uses a direction and a radius. Its
-- nominal range of zero only constrains the origin, not the selected tile.
function M.reach(p,t)
    local reach=p:getTalentRange(t)
    if reach==0 and t.requires_target and t.target then
        local tg=p:getTalentTarget(t)
        if tg and tg.type=="cone" and (tg.radius or 0)>0 then return tg.radius end
    end
    return reach
end

-- Higher priority groups never bypass range, required conditions or blast safety.
local function priority(prefs,z,a,d,n)
    for i,w in ipairs(prefs) do
        if Match.matches(w,z,a,d,n) then return i end
    end
end

local function pick(z,rule,step,lock)
    local p,id=z.p,step.skill
    local t=p.talents_def[id]
    if id:sub(1,1)~="@" then
        if not t or not p:knowTalent(id) or t.mode=="passive" or p:isTalentCoolingDown(t) then return end
        if t.mode=="sustained" and p:isTalentActive(id) then return end
    end
    if z.used[id] then return end
    local which=step.target or (not lock and rule.target) or "focus"
    local range=t and not step.self and M.reach(p,t)
    local cone
    if step.aimCone then
        local tg=t and t.target and p:getTalentTarget(t)
        if not tg or tg.type~="cone" or tg.range~=0 or (tg.radius or 0)<1 or step.self then return end
        cone,range=tg.radius,nil
    end
    local radius=step.radius or (t and p:getTalentRadius(t)) or 1
    if id=="T_THROW_BOMB" then
        local ammo=p:hasAlchemistWeapon()
        if not ammo then return end
        range=(range or 0)+(ammo.alchemist_bomb and ammo.alchemist_bomb.range or 0)
    end
    local pool,prefs=z.enemies,step.prefer
    -- Keep support, movement away from danger, healing and shutdown rules
    -- available even when a phase makes direct attacks ineffective.
    local restrict=z.plan.skipTargets and which~="ally" and which~="golem" and not step.self and
        (id:sub(1,1)~="@" or id=="@melee" or id=="@approach" or id=="@guard" or id=="@kite")
    local focus=z.focus
    if restrict and focus and priority(z.plan.skipTargets,z,focus,distance(p,focus),nearby(z,focus,radius)) then
        z.skipped=true
        if z.manualFocus and which=="focus" then return end
        focus=nil
    end
    if which=="golem" then
        -- Only refit a living, visible party member on this map. The native
        -- skill otherwise has a separate 20-turn resurrection action.
        local g,m=p.alchemy_golem,game.level.map
        if not g or g.dead or not g.x or not g.y or not m:isBound(g.x,g.y) or not m.seens(g.x,g.y)
            or m(g.x,g.y,m.ACTOR)~=g or not p:canSee(g) or p:reactionToward(g)<0 then return end
        pool={{actor=g}}
    elseif which=="ally" then pool=companions(z)
    elseif which=="focus" and (focus or lock or not restrict) and (not prefs or lock or z.manualFocus or #pool<=1) then
        prefs=nil
        pool={{actor=lock or z.focus}}
    end
    local best,bestScore,bestTier
    local alternates=id=="@approach" and step.clearTerrain and which=="nearest" and not lock
        and not z.manualFocus and not prefs and {} or nil
    for _,entry in ipairs(pool) do
        local a=entry.actor
        local d=a and distance(p,a)
        local aim=cone and Position.coneAim(p,a,cone)
        if (not cone or aim) and (not range or d and d<=range)
            and (id~="@melee" or d and d<=1) then
            local center=step.self and p or a
            local count=center and nearby(z,center,radius) or 0
            if restrict and a and priority(z.plan.skipTargets,z,a,d,count) then
                z.skipped=true
            elseif t and step.clearTerrain and a and Position.terrainLine(game.level.map,p.x,p.y,a)==false then
                z.obstacle=true
            elseif Match.matches(step.when,z,a,d,count) and
                (not step.avoidFriends or center and clearBlast(z,center,radius,t)) and
                (not step.avoidLine or clearLine(z,a,t,step.friendBuffer)) then
                local preferred=prefs and priority(prefs,z,a,d,count)
                -- With the default selector, a miss keeps the original focus.
                if preferred or not prefs or which~="focus" or not focus or a==focus then
                    if alternates then alternates[#alternates+1]=a end
                    local tier=preferred or math.huge
                    local value=a and score(which,a,d,count) or 0
                    if not best or tier<bestTier or tier==bestTier and
                            (value<bestScore or value==bestScore and d<best.dist) then
                        best={target=a,dist=d,cluster=count,preferred=preferred,radius=radius,aim=aim}
                        bestScore,bestTier=value,tier
                    end
                end
            end
        end
    end
    if best then best.alternates=alternates end
    return best
end

local function use(z,step,pick)
    local p,id,a,d=z.p,step.skill,pick.target,pick.dist
    if inscriptions[id] then return inscribe(p,id,z.cast) end
    if id=="@stop" or id=="@withdraw" then return id end
    if id=="@wait" or id=="@reload" then
        if id=="@reload" and (not z.ammo or z.ammo>0 or p:hasEffect(p.EFF_TRUESHOT)) then return end
        T.verb=id:sub(2)
        p:waitTurn()
    elseif id=="@item" then
        if p.no_inventory_access then return end
        for slot,bag in pairs(p.inven) do
            if type(slot)=="number" and (slot==p.INVEN_INVEN or bag.worn) then
                for index,item in ipairs(bag) do
                    if not item.__transmo and item:isIdentified() and V.item(item).name==step.item then
                        T.verb=id
                        local before=T.actions
                        local done=p:playerUseItem(item,index,bag)
                        if done or T.actions~=before or game:hasDialogUp() or game.target_mode then return id end
                        return
                    end
                end
            end
        end
        return
    elseif id=="@swap" then
        local bag=p.inven[p.INVEN_QS_MAINHAND]
        if p.no_inventory_access or not bag or not bag[1] then return end
        local first=bag[1]
        T.verb=id
        p:quickSwitchWeapons()
        if bag[1]==first then return end
    elseif not a and not step.self then return
    elseif id=="@ghostwalk" or id=="@tumble" then
        local selectTile=id=="@tumble" and Position.tumble or Position.ghostWalk
        local talent=id=="@tumble" and "T_TUMBLE" or "T_GHOST_WALK"
        local dest=selectTile(p,z.enemies)
        local x,y=p.x,p.y
        if not dest or not z.cast(p,talent,dest) then return end
        pick.landing={x=p.x,y=p.y,fromX=x,fromY=y,requestedX=dest.x,requestedY=dest.y}
        return talent
    elseif id=="@disengage" then
        local dest=Position.disengage(p,a,z.enemies)
        if not dest or not z.cast(p,"T_DISENGAGE",a,dest) then return end
        pick.landing={x=dest.x,y=dest.y}
        return "T_DISENGAGE"
    elseif id=="@circle" then
        pick.dir=Position.circle(p,a,z.enemies,z.fight)
        if not pick.dir then return end
    elseif id=="@screen" then
        local x,y=p.x,p.y
        pick.dir=Position.screen(p,a,z.enemies,companions(z))
        if not pick.dir then return end
        pick.landing={fromX=x,fromY=y,x=p.x,y=p.y,
            requestedX=x+(pick.dir-1)%3-1,requestedY=y+1-math.floor((pick.dir-1)/3)}
    elseif id=="@guard" then
        pick.dir=Position.guard(p,a,z.enemies,companions(z))
        if not pick.dir then return end
    elseif id=="@flank" then
        if not z.intercept then return end
        pick.dir=Position.flank(p,a,z.enemies,companions(z))
        if not pick.dir then return end
    elseif id=="@sidestep" then
        pick.dir=Position.sidestep(p,z.state.incoming,z.enemies)
        if not pick.dir then return end
    elseif id=="@cover" then
        local x,y=p.x,p.y
        pick.dir=Position.cover(p,a,z.enemies)
        if not pick.dir then return end
        pick.landing={fromX=x,fromY=y,x=p.x,y=p.y,
            requestedX=x+(pick.dir-1)%3-1,requestedY=y+1-math.floor((pick.dir-1)/3)}
    elseif id=="@approach" or id=="@kite" or id=="@retreat" then
        local goal=pick.goal or step.distance or 1
        if id=="@retreat" or id=="@kite" and d<goal then
            local x,y=p.x,p.y
            pick.dir=Position.retreat(p,a,z.enemies)
            if pick.dir then
                pick.landing={fromX=x,fromY=y,x=p.x,y=p.y,
                    requestedX=x+(pick.dir-1)%3-1,requestedY=y+1-math.floor((pick.dir-1)/3)}
            end
        elseif step.clearTerrain and d<=goal then
            local x,y=p.x,p.y
            local shot
            pick.dir,shot=Position.firingStep(p,a,z.enemies,goal,pick.alternates,step.searchCells)
            if pick.dir then
                if shot and shot~=a then
                    pick.target,pick.dist=shot,core.fov.distance(x,y,shot.x,shot.y)
                    pick.cluster=nearby(z,shot,pick.radius)
                end
                z.obstacle=true
                pick.landing={fromX=x,fromY=y,x=p.x,y=p.y,
                    requestedX=x+(pick.dir-1)%3-1,requestedY=y+1-math.floor((pick.dir-1)/3)}
            end
        elseif d>goal then
            pick.dir,pick.frontier=Position.advance(p,a,goal,id=="@approach")
        end
        if not pick.dir then return end
    elseif id=="@melee" then
        T.verb="attack"
        p:move(a.x,a.y)
    elseif not z.cast(p,id,step.self and p or pick.aim or a) then return end
    return id
end

-- Keep the best value for each target. Healing, changing targets or pacing
-- back and forth at the same distance cannot keep resetting the timer.
function M.stalled(s,target,dist,limit)
    if not s.progress then s.progress={at=T.actions} end
    local progress=s.progress
    local hp=target.life+(target.damage_shield_absorb or 0)
    local best=progress[target]
    if not best or hp<best.hp or dist<best.dist then
        progress[target]={hp=best and math.min(hp,best.hp) or hp,dist=best and math.min(dist,best.dist) or dist}
        progress.at=T.actions
    end
    return T.actions-progress.at>=limit
end


local function tryStep(z,i,rule,step,j,lock,continuation)
    if z.shotGuard then
        local t=z.p.talents_def[step.skill]
        if not step.self or not t or t.mode~="activated" or t.no_energy~=true then return end
    end
    if z.urgent and step.skill~="@cleanse" and (not rule.interrupt or not (step.self or inscriptions[step.skill])) then return end
    local choice=pick(z,rule,step,lock)
    if not choice then return end
    if step.rangeSkill then
        local t=z.p.talents_def[step.rangeSkill]
        if not t or not z.p:knowTalent(step.rangeSkill) then return end
        local reach=M.reach(z.p,t)
        if type(reach)~="number" or reach<1 then return end
        -- Search for a firing position, even if the target's bank cannot
        -- be reached on foot. Recompute range after every weapon change.
        choice.goal=math.min(reach,step.distance or reach)
    end
    local pursuit
    if step.skill=="@approach" and (z.plan.pursue or 0)>0 and choice.target then
        pursuit={x=choice.target.x,y=choice.target.y,remaining=z.plan.pursue,range=choice.goal or step.distance or 1}
    end
    local before=T.actions
    local reflect=Match.reflect(choice.target)
    -- Damage from an instant beam can precede useEnergy and the action row.
    -- Link all synchronous events to the eventual receipt without reordering.
    local decision,sight,tx,ty
    if T.enabled then
        decision=T.seq+1
        if choice.target then tx,ty=choice.target.x,choice.target.y end
        if step.skill=="@guard" then companions(z) end
        if (step.avoidFriends or step.avoidLine or step.skill=="@guard") and choice.target then
            sight={x=z.p.x,y=z.p.y,tx=choice.target.x,ty=choice.target.y,
                radius=step.avoidFriends and choice.radius or 0,margin=step.friendBuffer,allies={}}
            for _,e in ipairs(z.allies or {}) do
                local ally=e.actor
                sight.allies[#sight.allies+1]={name=V.clean(ally:getName()),x=ally.x,y=ally.y}
            end
        end
        T.decision=decision
    end
    local id=use(z,step,choice)
    T.decision=nil
    if not id then return end
    local f,a=z.fight,choice.target
    z.state.pursuit=pursuit
    local instant=T.actions==before
    if instant then z.used[step.skill]=true z.used[id]=true end
    f.last,f.alias=id,step.skill
    f.used[id],f.used[step.skill],f.fired[i]=T.actions,T.actions,T.actions
    if not continuation then f.counts[i]=(f.counts[i] or 0)+1 end
    if rule.combo then
        f.chain=j<#rule.combo and {index=i,next=j+1,target=lock or a} or nil
    end
    local stats=z.stats
    stats.decisions=stats.decisions+1
    stats.skill,stats.label,stats.target=id,rule.label,a and a:getName()
    stats.step,stats.total,stats.rule=j,rule.combo and #rule.combo,i
    stats.dir=choice.dir
    stats.aim,stats.landing=choice.aim,choice.landing
    stats.chain=f.chain and f.chain.next
    if a and z.task=="floor" and z.p:reactionToward(a)<0 then z.state.foe=V.clean(stats.target):lower() end
    T.event("tactic",{name=stats.target,plan=stats.plan,rule=i,label=rule.label,skill=id,decision=decision,sight=sight,
            targetUnit=T.enabled and a and T.actorKey(a) or nil,targetX=tx,targetY=ty,
            adjacentFoes=z.adjacentFoes,adjacentAllies=z.adjacentAllies,
            hp=z.hp,range=choice.dist,enemies=#z.enemies,ammo=z.ammo,summons=z.summons,instant=instant,
            phase=z.shotGuard and "projectile" or z.recover and "recovery" or z.boss and "boss" or "normal",step=j,total=stats.total,dir=choice.dir,
            cluster=choice.cluster,action=z.step,goalRange=choice.goal,preferred=choice.preferred,landing=choice.landing,aim=choice.aim,
            avoidedLine=z.intercept,blockedTerrain=z.obstacle,skippedTargets=z.skipped,frontier=choice.frontier,shieldReflect=reflect>0 and reflect or nil,
            incoming=id=="@sidestep" and z.state.incoming or nil})
    if id=="@stop" then return "policy-stop" end
    if id=="@withdraw" then return "withdraw" end
    return true
end

local function visible(z,target)
    for _,e in ipairs(z.enemies) do if e.actor==target then return true end end
    for _,e in ipairs(companions(z)) do if e.actor==target then return true end end
end

local function combo(z,i,r,chain)
    local lock=chain and chain.target
    if lock and not visible(z,lock) then return end
    local target=lock or z.focus
    local d=target and distance(z.p,target)
    local n=target and nearby(z,target,1) or 0
    if r.cancelWhen and Match.matches(r.cancelWhen,z,target,d,n) then return end
    if not chain and not Match.matches(r.when,z,target,d,n) then return end
    for j=chain and chain.next or 1,#r.combo do
        local step=r.combo[j]
        local done=tryStep(z,i,r,step,j,lock,chain)
        if done or not step.optional then return done end
    end
end

local function choose(z)
    local rules,f=z.plan.rules,z.fight
    local skipped
    -- Defensive interrupts preempt a pending combo, then the same target
    -- must be visible again before continuing. Failed steps cost no turn.
    for pass=1,2 do
        if pass==2 and f.chain and not z.recover and not z.shotGuard then
            local chain=f.chain
            f.chain=nil
            local done=combo(z,chain.index,rules[chain.index],chain)
            if done then return done end
            skipped=chain.index
        end
        for i,r in ipairs(rules) do
            local fired=f.fired[i]
            if (not not r.onProjectile)==(not not z.shotGuard) and i~=skipped and not r.disabled and
               (not z.recover or r.recover) and (not not r.interrupt)==(pass==1) and
               (not r.maxUses or (f.counts[i] or 0)<r.maxUses) and
               (not fired or not r.once and T.actions-fired>=(r.interval or 0)) then
                local done
                if r.combo then done=combo(z,i,r) else done=tryStep(z,i,r,r) end
                if done then return done end
            end
        end
    end
end

function M.decide(p,c,s,target,enemies,hp,cast,plan,damage,recover,shotGuard)
    local urgent=status(p)
    if not target and not urgent and not recover and not shotGuard then return "clear" end
    local boss=s.bossStart~=nil
    local key=boss and "boss" or "combat"
    local f=s.fight
    if not f or f.plan~=plan or f.boss~=boss then
        f={plan=plan,boss=boss,at=T.actions,fired={},used={},counts={},loss={}}
        s.fight=f
        s.cost[key]={plan=plan.name,decisions=0}
    end
    if f.instantAt~=T.actions then
        f.instantAt=T.actions
        f.instant={}
        f.loss[T.actions%64]=0
    end
    f.loss[T.actions%64]=f.loss[T.actions%64]+math.max(0,damage or 0)/math.max(1,p.max_life)
    if target and M.stalled(s,target,distance(p,target),plan.stall or 18) then return "combat-loop" end
    local quiver=p.inven[p.INVEN_QUIVER]
    local ammo=quiver and quiver[1] and quiver[1].combat
    local z={p=p,task=c.task,state=s,plan=plan,focus=target,enemies=enemies,hp=hp,
        ammo=ammo and ammo.shots_left,urgent=urgent,boss=boss,fight=f,step=T.actions-f.at+1,
        stats=s.cost[key],cast=cast,used=f.instant,recover=recover,shotGuard=shotGuard,manualFocus=c.focus and c.focus~=""}
    local done=choose(z)
    if not recover or done then s.cost.latest=key end
    if recover or shotGuard then return done end
    if done==true then return end
    if done then return done end
    if p:knowTalent("T_SHOOT") and not p:hasArcheryWeapon() then return "weapon-unavailable" end
    return urgent or "tactics"
end

M.status=status
return M
