-- Short combat moves. Only navigate known terrain. Only avoid actors we see.
local T=require "mod.class.ai.Trace"
local M={}
local dirs={1,2,3,4,6,7,8,9}
local distance=core.fov.distance
local function step(x,y,d) return x+(d-1)%3-1,y+1-math.floor((d-1)/3) end

-- Direct a short cone towards a visible foe without claiming that the
-- effect reaches them. Stop the aim point at the last visible cell in range.
function M.coneAim(p,target,reach)
    local m=game.level.map
    if not target or not reach or reach<1 or not m.seens(target.x,target.y) or not p:canSee(target) then return end
    local ray=core.fov.line(p.x,p.y,target.x,target.y)
    local dest
    for i=1,reach do
        local x,y=ray:step()
        if not x or not m:isBound(x,y) or not m.seens(x,y) or distance(p.x,p.y,x,y)>reach then break end
        local g=m(x,y,m.TERRAIN)
        if not g or g.block_sight==true or g.does_block_move then break end
        dest={x=x,y=y,__no_self=true}
        if x==target.x and y==target.y then break end
    end
    return dest
end

local function open(p,m,x,y)
    if not m:isBound(x,y) then return false end
    local visible=m.seens(x,y)
    local restricted=game and game.zone and (game.zone.no_autoexplore or game.level.no_autoexplore)
    if restricted and not visible then return false end
    if not visible and not m.has_seens(x,y) and not m.remembers(x,y) then return nil end
    local g=m(x,y,m.TERRAIN)
    if not g or g.air_level or restricted and g.name=="unstable sand tunnel" or not p:canMove(x,y,true) then return false end
    local trap=m(x,y,m.TRAP)
    if trap and trap:knownBy(p) then return false end
    local a=visible and m(x,y,m.ACTOR)
    return not (a and p:canSee(a))
end

-- A transparent wall can block a projectile even with an unobstructed
-- field of view. Use only currently visible terrain, never actors in fog.
function M.terrainLine(m,x,y,a)
    local n=math.max(math.abs(x-a.x),math.abs(y-a.y))
    if n<2 then return true end
    local line=core.fov.line(x,y,a.x,a.y)
    for i=1,n do
        local u,v=line:step()
        if not u or not m:isBound(u,v) or not m.seens(u,v) then return nil end
        if u==a.x and v==a.y then return true end
        local g=m(u,v,m.TERRAIN)
        if not g then return nil end
        if (g.does_block_move or g.block_move==true) and g.pass_projectile~=true then return false end
    end
end

-- Look for the first reachable shot, taking one ordinary step before
-- re-evaluating enemies, cooldowns and the safety of the remaining route.
function M.firingStep(p,target,enemies,reach,alternates,cells)
    local m=game.level.map
    if p:attr("never_move") or p:attr("confused") or p:attr("blind") or p:attr("encased_in_ice")
        or M.terrainLine(m,p.x,p.y,target)~=false then return end
    local start=p.x+m.w*p.y
    local queue,first,depth={start},{[start]=0},{[start]=0}
    local i=1
    while i<=#queue and i<=(cells or 96) do
        local key=queue[i]
        i=i+1
        local x,y=key%m.w,math.floor(key/m.w)
        for _,dir in ipairs(dirs) do
            local nx,ny=step(x,y,dir)
            local k=nx+m.w*ny
            if not first[k] and m:isBound(nx,ny) and m.seens(nx,ny) then
                first[k]=key==start and dir or first[key]
                local g=m(nx,ny,m.TERRAIN)
                local ok=g and not g.change_zone and not g.change_level and g.name~="unstable sand tunnel"
                    and open(p,m,nx,ny)
                if ok then
                    for _,foe in ipairs(enemies) do
                        if distance(nx,ny,foe.actor.x,foe.actor.y)<=1 then ok=false break end
                    end
                end
                if ok then
                    local shot
                    if distance(nx,ny,target.x,target.y)<=reach and M.terrainLine(m,nx,ny,target) then shot=target end
                    if not shot and alternates then
                        for _,foe in ipairs(alternates) do
                            if foe~=target and distance(nx,ny,foe.x,foe.y)<=reach and M.terrainLine(m,nx,ny,foe) then
                                shot=foe break
                            end
                        end
                    end
                    if shot then
                        local d=first[k]
                        local tx,ty=step(p.x,p.y,d)
                        local before=T.actions
                        T.verb="approach"
                        p:attackOrMoveDir(d)
                        if T.actions~=before or game:hasDialogUp() or p.x==tx and p.y==ty then return d,shot end
                        return
                    end
                    depth[k]=depth[key]+1
                    if depth[k]<10 then queue[#queue+1]=k end
                end
            end
        end
    end
end

-- Switch places with a healthy, directly controlled summon behind us.
-- No escorts, bystanders, alchemist golems or movement into another foe.
function M.screen(p,target,enemies,friends)
    if #enemies~=1 or not target or distance(p.x,p.y,target.x,target.y)~=1 or
        p:attr("never_move") or p:attr("confused") or p:attr("blind") or p:attr("encased_in_ice") then return end
    local m=game.level.map
    local function safe(x,y)
        if not m:isBound(x,y) or not m.seens(x,y) then return false end
        local g,trap=m(x,y,m.TERRAIN),m(x,y,m.TRAP)
        return g and not g.air_level and not g.change_zone and not g.change_level and not (trap and trap:knownBy(p))
    end
    if not safe(p.x,p.y) then return end
    local dx,dy=p.x-target.x,p.y-target.y
    local best,chosen
    for _,v in ipairs(friends) do
        local a=v.actor
        local u,w=a.x-p.x,a.y-p.y
        if math.max(math.abs(u),math.abs(w))==1 and u*dx+w*dy>0 and
           distance(a.x,a.y,target.x,target.y)>=2 and a.summoner==p and a~=p.alchemy_golem and not a.dead and
           a.life>=.65*a.max_life and not a:attr("never_move") and p:reactionToward(a)>0 and
           safe(a.x,a.y) and m(a.x,a.y,m.ACTOR)==a then
            -- Prefer a straight swap. An occupied rear diagonal may still
            -- put the summon on the attacker's side of the new position.
            local score=(u==dx and w==dy and 2 or 0)+a.life/a.max_life
            if not best or score>best then chosen,best=a,score end
        end
    end
    if not chosen then return end
    local x,y=chosen.x,chosen.y
    local dir=5+x-p.x-3*(y-p.y)
    local count=T.actions
    T.verb="screen"
    p:attackOrMoveDir(dir)
    if T.actions~=count or game:hasDialogUp() or p.x==x and p.y==y then return dir end
end

-- Interpose between a visible friendly and a single adjacent attacker.
-- Use the ordinary bump command. Only the game may decide if displacement
-- succeeds, whether to open a dialog and how much energy the move costs.
function M.guard(p,target,enemies,friends)
    local m=game.level.map
    if p:attr("never_move") or p:attr("confused") or p:attr("encased_in_ice")
        or p:attr("blind") or not target or distance(p.x,p.y,target.x,target.y)~=2 then return end
    local function safe(x,y)
        if not m.seens(x,y) then return false end
        local terrain,trap=m(x,y,m.TERRAIN),m(x,y,m.TRAP)
        return terrain and not terrain.air_level and not (trap and trap:knownBy(p))
    end
    if not safe(p.x,p.y) then return end
    for _,e in ipairs(enemies) do
        if distance(p.x,p.y,e.actor.x,e.actor.y)<=1 then return end
    end
    for _,f in ipairs(friends) do
        local a=f.actor
        local x,y=a.x,a.y
        if p:reactionToward(a)>0 and safe(x,y) and distance(p.x,p.y,x,y)==1
            and distance(x,y,target.x,target.y)==1 then
            local exposed=false
            for _,e in ipairs(enemies) do
                if e.actor~=target and distance(x,y,e.actor.x,e.actor.y)<=1 then exposed=true end
            end
            if not exposed then
                for _,dir in ipairs(dirs) do
                    local nx,ny=step(p.x,p.y,dir)
                    if nx==x and ny==y then
                        local count=T.actions
                        T.verb="guard"
                        p:attackOrMoveDir(dir)
                        if T.actions~=count or game:hasDialogUp() or p.x==x and p.y==y then return dir end
                        return
                    end
                end
            end
        end
    end
end

-- Breadth first search finds the shortest approach, including a necessary
-- sideways step. Each input boundary reevaluates occupied cells and targets.
function M.advance(p,target,range,allowFrontier)
    local m=game.level.map
    local start=p.x+p.y*m.w
    local seen={[start]=true}
    local queue={start}
    local first={}
    local i=1
    range=range or 1
    local initial=distance(p.x,p.y,target.x,target.y)
    if initial<=range or p:attr("never_move") then return end
    local frontier,best=nil,initial
    while i<=#queue and i<=384 do
        local n=queue[i]
        i=i+1
        local x,y=n%m.w,math.floor(n/m.w)
        for _,dir in ipairs(dirs) do
            local nx,ny=step(x,y,dir)
            local k=nx+ny*m.w
            if not seen[k] and m:isBound(nx,ny) then
                seen[k]=true
                local passable=open(p,m,nx,ny)
                if passable then
                    local move=first[n] or dir
                    if distance(nx,ny,target.x,target.y)<=range then
                        T.verb="approach"
                        p:attackOrMoveDir(move)
                        return move
                    end
                    first[k]=move
                    queue[#queue+1]=k
                elseif passable==nil and allowFrontier and first[n] then
                    -- An illuminated enemy may be visible beyond a dark gap.
                    -- Stop the search at the last known tile, never enter the
                    -- unknown cell. The very first step must reduce range too.
                    local d=distance(x,y,target.x,target.y)
                    if d<best and distance(nx,ny,target.x,target.y)<d then
                        local sx,sy=step(p.x,p.y,first[n])
                        if m.seens(sx,sy) and distance(sx,sy,target.x,target.y)<initial then
                            frontier,best=first[n],d
                        end
                    end
                end
            end
        end
    end
    if frontier then
        T.verb="approach"
        p:attackOrMoveDir(frontier)
        return frontier,true
    end
end

-- A visible wall along the prospective shot is evidence of cover. Never
-- sample remembered terrain through fog or assume that darkness blocks fire.
local function screened(m,foe,x,y)
    local ray=core.fov.line(foe.x,foe.y,x,y)
    for i=1,math.max(math.abs(x-foe.x),math.abs(y-foe.y)) do
        local a,b=ray:step()
        if not a or (a==x and b==y) then break end
        if m.seens(a,b) then
            local g=m(a,b,m.TERRAIN)
            if g and g.does_block_move and g.block_sight==true then return true end
        end
    end
    return false
end

function M.cover(p,target,enemies)
    if p:attr("never_move") or p:attr("confused") or p:attr("blind") or p:attr("encased_in_ice") then return end
    local m=game.level.map
    local initial=distance(p.x,p.y,target.x,target.y)
    local best,chosen
    for _,dir in ipairs(dirs) do
        local x,y=step(p.x,p.y,dir)
        local d=distance(x,y,target.x,target.y)
        if d>=initial and m:isBound(x,y) and m.seens(x,y) and open(p,m,x,y) and screened(m,target,x,y) then
            local g=m(x,y,m.TERRAIN)
            local score=d
            for _,e in ipairs(enemies) do
                local a=e.actor
                local r=distance(x,y,a.x,a.y)
                if r<=1 or g.change_zone or g.change_level or g.name=="unstable sand tunnel" then score=nil break end
                score=score+math.min(5,r)+(screened(m,a,x,y) and 8 or 0)
            end
            if score and (not best or score>best) then chosen,best=dir,score end
        end
    end
    if chosen then
        local x,y=step(p.x,p.y,chosen)
        local count=T.actions
        T.verb="cover"
        p:attackOrMoveDir(chosen)
        if T.actions~=count or game:hasDialogUp() or p.x==x and p.y==y then return chosen end
    end
end

-- Only the tiles reported by Player:spotHostiles are supplied. Do not
-- inspect the source, destination, damage or homing state of a projectile.
function M.sidestep(p,shots,enemies,preview)
    if not shots or p:attr("never_move") then return end
    local m=game.level.map
    local best,chosen
    for _,dir in ipairs(dirs) do
        local x,y=step(p.x,p.y,dir)
        if m:isBound(x,y) and m.seens(x,y) and open(p,m,x,y) then
            local dx,dy=x-p.x,y-p.y
            local margin=2
            for _,q in ipairs(shots) do
                local u,v=q.x-p.x,q.y-p.y
                local cross=math.abs(dx*v-dy*u)/math.max(1,math.sqrt(u*u+v*v))
                margin=math.min(margin,cross)
            end
            if margin>=.7 then
                local score=margin*5
                for _,e in ipairs(enemies) do
                    local a=e.actor
                    local d=distance(x,y,a.x,a.y)
                    if d<=1 or d<distance(p.x,p.y,a.x,a.y) then score=nil break end
                    score=score+math.min(9,d)*.2+(screened(m,a,x,y) and 3 or 0)
                end
                if score and (not best or score>best) then best,chosen=score,dir end
            end
        end
    end
    if preview then return chosen end
    if chosen then T.verb="sidestep" p:attackOrMoveDir(chosen) return chosen end
end

-- Look only for an adjacent firing position with a visible, unobstructed
-- path. The actual projectile is checked again after actors take their turn.
function M.flank(p,target,enemies,friends)
    if p:attr("never_move") then return end
    local m=game.level.map
    local best,chosen
    for _,dir in ipairs(dirs) do
        local x,y=step(p.x,p.y,dir)
        if m:isBound(x,y) and m.seens(x,y) and open(p,m,x,y) then
            local d=distance(x,y,target.x,target.y)
            local margin=M.lineMargin(p,x,y,target,friends,true)
            local score=margin>0 and (4*math.min(2,margin)-d*.1)
            if score then
                for _,e in ipairs(enemies) do
                    local a=e.actor
                    local r=distance(x,y,a.x,a.y)
                    if r<=1 or r<distance(p.x,p.y,a.x,a.y) then score=nil break end
                    score=score+math.min(5,r)*.2
                end
            end
            if score and (not best or score>best) then chosen,best=dir,score end
        end
    end
    if chosen then T.verb="flank" p:attackOrMoveDir(chosen) return chosen end
end

function M.lineMargin(p,sx,sy,a,friends,requireVisible)
    local m=game.level.map
    local function blocked(_,x,y)
        if not m:isBound(x,y) or not m.seens(x,y) then return requireVisible end
        return m:checkEntity(x,y,m.TERRAIN,"block_sight",p) or
            m:checkEntity(x,y,m.TERRAIN,"block_move",p) and not m:checkEntity(x,y,m.TERRAIN,"pass_projectile")
    end
    local ray=p:lineFOV(a.x,a.y,nil,blocked,sx,sy)
    local margin=math.huge
    for i=1,math.max(math.abs(a.x-sx),math.abs(a.y-sy)) do
        local x,y=ray:step()
        if not x or (requireVisible and blocked(nil,x,y)) then return 0 end
        for _,e in ipairs(friends) do
            margin=math.min(margin,distance(x,y,e.actor.x,e.actor.y))
        end
        if x==a.x and y==a.y then return margin end
    end
    return 0
end

-- After the straight retreat runs out of room, move along the perimeter
-- of a visible threat. No step may approach a hostile or enter melee.
function M.circle(p,target,enemies,fight)
    if not target or p:attr("never_move") or p:attr("confused") then return end
    local m=game.level.map
    fight.trail=fight.trail or {}
    fight.trail[p.x+p.y*m.w]=T.actions
    local best,chosen
    for _,dir in ipairs(dirs) do
        local x,y=step(p.x,p.y,dir)
        if m:isBound(x,y) and m.seens(x,y) and open(p,m,x,y) then
            local age=T.actions-(fight.trail[x+y*m.w] or -100)
            local score=math.min(age,8)+distance(x,y,target.x,target.y)*3
            for _,e in ipairs(enemies) do
                local a=e.actor
                local d=distance(x,y,a.x,a.y)
                if age<3 or d<=1 or d<distance(p.x,p.y,a.x,a.y) then score=nil break end
                if screened(m,a,x,y) then score=score+8 end
            end
            if score and (not best or score>best) then chosen,best=dir,score end
        end
    end
    if chosen then T.verb="circle" p:attackOrMoveDir(chosen) return chosen end
end

-- Disengage asks for an enemy, then for a tile on the ray through the user.
-- Only consider rays made entirely of observed cells. The original talent
-- still checks blockers, exhaustion, range and the final landing location.
function M.disengage(p,target,enemies)
    local id="T_DISENGAGE"
    if not p:knowTalent(id) or p:isTalentCoolingDown(id) or p:attr("never_move")
        or p:attr("confused") or p:attr("encased_in_ice") then return end
    local t,m=p.talents_def[id],game.level.map
    local range=distance(p.x,p.y,target.x,target.y)
    if range<1 or range>p:getTalentRange(t) or not m.seens(target.x,target.y) or not p:canSee(target) then return end
    local limit=t.getDist(p,t)
    local function valid(x,y)
        if not m:isBound(x,y) or not m.seens(x,y) or not open(p,m,x,y) then return end
        if distance(x,y,p.x,p.y)>limit or distance(x,y,target.x,target.y)<=range then return end
        local ray=core.fov.line(target.x,target.y,x,y)
        local pass=false
        for i=1,range+limit+3 do
            local u,v=ray:step()
            if not u or not m.seens(u,v) then return end
            if u==p.x and v==p.y then pass=true
            elseif pass and not open(p,m,u,v) then return end
            if u==x and v==y then return pass end
        end
    end
    local best,choice
    for x=p.x-limit,p.x+limit do
        for y=p.y-limit,p.y+limit do
            if valid(x,y) then
                local near,score=99,0
                for _,e in ipairs(enemies) do
                    local a=e.actor
                    local dst=distance(x,y,a.x,a.y)
                    if dst<distance(p.x,p.y,a.x,a.y) then near=0 break end
                    near=math.min(near,dst)
                    score=score+math.min(8,dst)+(screened(m,a,x,y) and 6 or 0)
                end
                score=score+near*4
                if near>=3 and (not best or score>best) then
                    best,choice=score,{x=x,y=y,__no_self=true}
                end
            end
        end
    end
    return choice
end

-- Only visible, legal cells. The original talent checks the final position.
local function escapeLanding(p,enemies,id)
    local m=game.level.map
    local reach=p:getTalentRange(p.talents_def[id])
    local choice,best
    for x=p.x-reach,p.x+reach do
        for y=p.y-reach,p.y+reach do
            local dist=distance(p.x,p.y,x,y)
            if dist>=2 and dist<=reach and m:isBound(x,y) and m.seens(x,y)
                and open(p,m,x,y) and p:hasLOS(x,y) then
                local g=m(x,y,m.TERRAIN)
                local near,total=99,0
                for _,e in ipairs(enemies) do
                    local a=e.actor
                    local d=distance(x,y,a.x,a.y)
                    if d<3 or d<distance(p.x,p.y,a.x,a.y) then near=0 break end
                    near=math.min(near,d)
                    total=total+math.min(d,8)
                end
                local score=near*4+total
                if near>0 and not g.change_zone and not g.change_level and g.name~="unstable sand tunnel"
                    and (not best or score>best) then
                    choice,best={x=x,y=y,__no_self=true},score
                end
            end
        end
    end
    return choice
end

function M.ghostWalk(p,enemies)
    local id="T_GHOST_WALK"
    if #enemies==0 or not p:knowTalent(id) or p:isTalentCoolingDown(id)
        or p:attr("confused") or p:attr("blind") or p:attr("encased_in_ice")
        or p:attr("no_teleport") or p:attr("cant_teleport") or p:hasEffect("EFF_DIMENSIONAL_ANCHOR")
        or p:hasEffect("EFF_GHOST_WALK") then return end
    return escapeLanding(p,enemies,id)
end

function M.tumble(p,enemies)
    local id="T_TUMBLE"
    if #enemies==0 or not p:knowTalent(id) or p:isTalentCoolingDown(id)
        or p:attr("never_move") or p:hasHeavyArmor() or p:attr("confused")
        or p:attr("blind") or p:attr("encased_in_ice") or p:hasEffect("EFF_FROZEN") then return end
    local t=p.talents_def[id]
    if not t or t.no_energy~=true then return end
    local _,short=require("mod.class.ai.View").fixedCosts(p,t)
    if short then return end
    return escapeLanding(p,enemies,id)
end

function M.retreat(p,target,enemies)
    if p:attr("never_move") or p:attr("confused") or p:attr("blind") or p:attr("encased_in_ice") then return end
    local m=game.level.map
    local initial=distance(p.x,p.y,target.x,target.y)
    local best,chosen
    for _,dir in ipairs(dirs) do
        local x,y=step(p.x,p.y,dir)
        local d=distance(x,y,target.x,target.y)
        if d>initial and m:isBound(x,y) and m.seens(x,y) and open(p,m,x,y) then
            local g=m(x,y,m.TERRAIN)
            local allowed=not g.change_zone and not g.change_level and g.name~="unstable sand tunnel"
            local score=d
            for _,e in ipairs(enemies) do
                local r=distance(x,y,e.actor.x,e.actor.y)
                if r<=1 then allowed=false break end
                score=score+math.min(4,r)
            end
            if allowed and (not best or score>best) then chosen,best=dir,score end
        end
    end
    if chosen then
        local x,y=step(p.x,p.y,chosen)
        local count=T.actions
        T.verb="retreat"
        p:attackOrMoveDir(chosen)
        if T.actions~=count or game:hasDialogUp() or p.x==x and p.y==y then return chosen end
    end
end
return M
