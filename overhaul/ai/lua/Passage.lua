-- Follow *observed* moving diggers and the openings they leave behind.
-- No access to hidden rooms, guide AI, projectile sources or terrain timers.
local V=require "mod.class.ai.View"
local T=require "mod.class.ai.Trace"
local M={}
local memories=setmetatable({},{__mode="k"})
local dirs={2,4,6,8,1,3,7,9}
local function step(x,y,d)return x+(d-1)%3-1,y+1-math.floor((d-1)/3) end
local function dist(x,y,u,v)return math.max(math.abs(x-u),math.abs(y-v)) end
local function key(m,x,y)return 1+x+y*m.w end
local function state(m)
    if not memories[m] then
        memories[m]={seen={},last={},fresh={},stable={},visits={},known=0,waits=0,crossings=0,total=0}
    end
    return memories[m]
end

local function observe(p,m,r,c)
    local nodes,guides={},{}
    local radius=math.max(10,p.sight or 0)
    for x=math.max(0,p.x-radius),math.min(m.w-1,p.x+radius) do
        for y=math.max(0,p.y-radius),math.min(m.h-1,p.y+radius) do
            if m.seens(x,y) then
                local i=key(m,x,y)
                local g=m(x,y,m.TERRAIN)
                local name=g and V.clean(g.name):lower() or ""
                if not r.seen[i] then r.known=r.known+1 end
                if name==c.wall then r.moving=true end
                local trap=m(x,y,m.TRAP)
                local open=g and not g.does_block_move and not g.air_level and not (trap and trap:knownBy(p))
                local tunnel=name==c.tunnel
                local a=m(x,y,m.ACTOR)
                if a==p or a and not p:canSee(a) then a=nil end
                local guide=a and p:reactionToward(a)>=0 and c.guides[V.clean(a:getName()):lower()]
                if guide then
                    guides[#guides+1]={x=x,y=y}
                    r.moving=true
                end
                if tunnel then
                    r.moving=true
                    if guide or (r.seen[i]=="wall" and game.turn-r.last[i]<=16) then r.fresh[i]=game.turn end
                else r.fresh[i]=nil end
                r.seen[i]=tunnel and "tunnel" or open and "floor" or "wall"
                r.last[i]=game.turn
                if open and not a then
                    nodes[i]={i=i,x=x,y=y,tunnel=tunnel,loot=m:getObject(x,y,1)~=nil,
                        exit=g.change_level and (tonumber(g.change_level) or 0)>0 and not g.change_zone,
                        chest=name:find("chest",1,true) and not name:find("opened",1,true)}
                end
            end
        end
    end
    return nodes,guides
end

local function trace(r,why,dir)
    T.event("passage",{mode=why,dir=dir,known=r.known,crossings=r.crossings,waits=r.waits})
end

-- The first contact can occur a tile away from a safe firing position.
-- Only step directly onto dry ground without closing on any visible threat.
function M.evacuate(p,c,s,enemies)
    local m=game.level.map
    local r=state(m)
    local nodes=observe(p,m,r,c)
    local best,choice
    for _,d in ipairs(dirs) do
        local x,y=step(p.x,p.y,d)
        local z=m:isBound(x,y) and nodes[key(m,x,y)]
        if z and not z.tunnel and p:canMove(x,y,true) then
            local margin=math.huge
            for _,v in ipairs(enemies) do
                local a=v.actor
                local gap=dist(x,y,a.x,a.y)
                if gap<dist(p.x,p.y,a.x,a.y) or gap<2 then margin=0 break end
                margin=math.min(margin,gap)
            end
            if margin>0 and (not best or margin>best) then best,choice=margin,d end
        end
    end
    if not choice then return "passage-risk" end
    trace(r,"evacuate",choice)
    T.verb="passage-evacuate"
    p:attackOrMoveDir(choice)
end

function M.advance(p,c,s)
    local m=game.level.map
    local r=state(m)
    local nodes,guides=observe(p,m,r,c)
    local here=nodes[key(m,p.x,p.y)]
    if not r.moving or not here then return "no-autoexplore" end
    r.total=r.total+1
    r.visits[here.i]=(r.visits[here.i] or 0)+1
    s.cost.passage={known=r.known,crossings=r.crossings,steps=r.total,waiting=r.waits,
                    tunnel=here.tunnel,guides=#guides}
    if not here.tunnel and r.trip then
        if not r.trip[here.i] then r.crossings=r.crossings+1 end
        trace(r,r.trip[here.i] and "retreat" or "land")
        r.trip=nil
    end
    local queue,head={here},1
    here.d=0
    local room={}
    local function expand(q,stable)
        for _,d in ipairs(dirs) do
            local x,y=step(q.x,q.y,d)
            local z=nodes[key(m,x,y)]
            if z and not z.d and m:isBound(x,y) and (not stable or not z.tunnel) then
                -- Walk only on recently *observed* openings. If a digger
                -- just passed through a tile in view, mark it for this trip.
                local age=game.turn-(r.fresh[z.i] or -100000)
                if not z.tunnel or age+10*(q.d+1)<=110 then
                    z.d=q.d+1
                    z.dir=q.dir or d
                    queue[#queue+1]=z
                end
            end
        end
    end
    -- Fill the stable connected component first, so a shortcut through
    -- collapsing terrain is never preferred to a dry route in the same room.
    if not here.tunnel then
        while head<=#queue do
            local q=queue[head]
            room[q.i]=true
            r.stable[q.i]=true
            expand(q,true)
            head=head+1
        end
    end
    head=1
    while head<=#queue do
        expand(queue[head],false)
        head=head+1
    end
    local best,choice,mode
    local function offer(q,score,label)
        if not best or score>best then best,choice,mode=score,q,label end
    end
    for _,q in ipairs(queue) do
        local visited=r.visits[q.i] or 0
        if room[q.i] then
            if q.loot and q.dir and not s.loot[q.i-1] then offer(q,1000-q.d,"loot") end
            if q.chest and visited<2 then offer(q,920-q.d,"chest") end
            local frontier=0
            for _,d in ipairs(dirs) do
                local x,y=step(q.x,q.y,d)
                if m:isBound(x,y) and not r.seen[key(m,x,y)] then frontier=frontier+1 end
            end
            if q.dir and visited==0 and frontier>0 then offer(q,800+frontier-q.d,"survey") end
            if q.exit then offer(q,750-q.d,"exit") end
        elseif not q.tunnel and (not r.trip or not r.trip[q.i]) then
            offer(q,(r.stable[q.i] and 330 or 680)-q.d-visited*2,"cross")
        elseif q.tunnel and q.dir and visited<4 then
            for _,a in ipairs(guides) do
                if dist(q.x,q.y,a.x,a.y)==1 then
                    offer(q,450-q.d-visited*8,"follow")
                end
            end
        elseif here.tunnel and q.dir and not q.tunnel then
            offer(q,200-q.d,"return")
        end
    end
    if choice and choice==here then
        if mode=="exit" then trace(r,"exit") return "passage-exit" end
        return "passage-choice"
    end
    if not here.tunnel and (r.waits>=c.wait or r.total>=(c.limit or 320)) then
        trace(r,"review")
        r.waits,r.total=0,0
        return "passage-review"
    end
    if choice then
        local x,y=step(p.x,p.y,choice.dir)
        local nextCell=nodes[key(m,x,y)]
        if not nextCell or not p:canMove(x,y,true) then return "passage-blocked" end
        if nextCell.tunnel and not here.tunnel then
            if p.life<p.max_life*.92 or p.air and p.air<p.max_air*.92 then return "passage-risk" end
            r.trip=room
            trace(r,mode,choice.dir)
        end
        r.waits=0
        T.verb="passage-"..mode
        p:attackOrMoveDir(choice.dir)
        return
    end
    if here.tunnel then return "passage-risk" end
    r.waits=r.waits+1
    T.verb="observe-passage"
    p:waitTurn()
end
return M
