-- One-way research channel. No decisions consult this module's snapshots.
local V=require "mod.class.ai.View"
local bridge=core.ai
local M={enabled=true,seq=0,actions=0,ticks=0}
local last=setmetatable({},{__mode="k"})
local effects=setmetatable({},{__mode="k"})
local launches=setmetatable({},{__mode="k"})
local prefix=tostring(os.time()).."-"
local function id(a)
    if not a or type(a)~="table" then return end
    if a==game.player then return "player" end
    local k=a.__ai_key
    if not k then
        game.__ai_serial=(game.__ai_serial or 0)+1
        k=prefix..tostring(game.__ai_serial)
        a.__ai_key=k
    end
    return k
end
-- For the private receipt only. Never put this identifier into the public view.
M.actorKey=id
function M.event(kind,data)
    if not M.enabled or not game then return end
    M.seq=M.seq+1
    if M.decision and data then data.decision=M.decision end
    bridge.emit({e=kind,n=M.seq,t=game.turn or 0,a=M.actions,lvl=game.player and game.player.level,
        z=game.zone and game.zone.short_name,d=game.level and game.level.level,data=data})
end
local function source(r,s)
    if not s or type(s)~="table" then return end
    r.src=id(s)
    r.source=s.name
    local owner=s
    for i=1,8 do if not owner.summoner then break end owner=owner.summoner end
    r.owner=id(owner)
    local via=s.__project_source
    if type(via)=="table" then
        if via.__is_projectile then r.projectile=id(via) r.launch=launches[via]
        elseif effects[via] then r.effect=effects[via] end
    end
    if s.__damage_shield_reflect_running then r.reflected=true end
end
local function trace(kind,a,b,c,d,e,f,flow)
    if not M.enabled or not game or not game.player then return end
    local p=game.player
    if kind=="drop" then
        if not game.level or e~=game.level.map then return end
        local o=V.item(b,true)
        o.x,o.y=c,d
        M.event(kind,o)
        return
    end
    if not a then return end
    if not (a==p or a.x or kind=="spawn" or kind=="death" or kind=="damage") then return end
    local r={unit=id(a),name=a.name}
    if kind=="spawn" or kind=="profile" then
        r=V.profile(a,true,true)
        r.unit=id(a)
        r.x,r.y=a.x or b,a.y or c
        r.faction=a.faction
        r.summoner=id(a.summoner)
    elseif kind=="damage" or kind=="death" then
        source(r,b)
        r.x,r.y=a.x,a.y
        local note=type(c)=="table" and c or {}
        if note.special_death_msg then r.cause=V.clean(tostring(note.special_death_msg)) end
        r.skill=type(note.source_talent)=="table" and note.source_talent.id or note.source_talent
        r.mode=note.source_talent_mode
        r.school=note.damtype
        r.rank=a.rank
        r.level=a.level
        r.hp=a.life
        r.maxhp=a.max_life
        if kind=="damage" then
            r.raw=note.ai_raw or note.initial_dam or d
            r.beforeResist=note.initial_dam
            r.incoming=d
            r.applied=e
            r.shield=math.max(0,f-(a.damage_shield_absorb or 0))
            r.loss=math.min(e,math.max(0,a.life-(a.die_at or 0)))
            r.overkill=e-r.loss
            if flow and flow.from then
                r.displacedBy=id(flow.from.actor)
                r.displacer=flow.from.actor.name
                flow.from.received=M.seq+1
            end
            if flow and flow.amount then
                r.displaced,r.redirectTo,r.redirectSeq=flow.amount,id(flow.to),flow.received
            end
            r.mitigation=r.raw-e-r.shield-(r.displaced or 0)
            r.crit=not not (note.damstate and note.damstate.crit_type)
            r.after=a.life-e
        end
    elseif kind=="heal" then
        source(r,b)
        r.healed,r.attempt=c,d
    elseif kind=="inscribe" then
        r.slot,r.previous,r.inscription=c,d,e
        r.item=V.item(b)
        M.dirty=true
    elseif kind=="winner" then
        r.how=b
    elseif kind=="effect+" or kind=="effect-" then
        r.effect=b
        if kind=="effect+" then effects[c]=b end
        r.turns=c.dur
        source(r,c.src)
    elseif kind=="projectile" then
        r.x,r.y=a.x,a.y
        r.tx,r.ty=b.x,b.y
        source(r,a.src)
        if M.decision and r.owner=="player" then launches[a]=M.decision end
    elseif kind=="skill" then
        r.skill,r.label=b.id,V.clean(b.name)
    elseif kind=="shot" or kind=="melee" then
        source(r,b)
        if kind=="shot" then r.x,r.y=a.x,a.y end
        r.skill=c and c.id
        r.hit,r.crit=not not d,not not e
    elseif kind=="level" then
        if a~=p then return end
        r.level=a.level
    elseif kind=="recycle" then
        r.item=V.item(b)
        if type(c)=="table" then for k,v in pairs(c) do r[k]=v end end
        M.dirty=true
    elseif kind=="store" then
        r.item,r.x,r.y=V.item(b),c,d
        M.dirty=true
    elseif kind=="transfer" then
        r.item,r.slot,r.loads=V.item(b,true),c,d
        M.dirty=true
    elseif b then
        r.item=V.item(b,true)
        r.slot=c
        if a==p then M.dirty=true end
    end
    M.event(kind,r)
end
function bridge.projectile(a)
    if M.enabled and not a.__ai_key then bridge.trace("projectile",a,a.project.def) end
end
function bridge.trace(...)
    if not M.enabled or M.error then return end
    local ok,why=pcall(trace,...)
    if not ok then M.error=tostring(why) end
end
function bridge.sample(a)
    if not M.enabled or not a.x or not game or not game.player then return end
    local l=last[a]
    if not l then
        last[a]={a.life,a.max_life,a.level,a.damage_shield_absorb,a.global_speed}
        if not a.__ai_key then bridge.trace("profile",a) end
    elseif l[1]~=a.life or l[2]~=a.max_life or l[3]~=a.level or l[4]~=a.damage_shield_absorb or l[5]~=a.global_speed then
        l[1],l[2],l[3],l[4],l[5]=a.life,a.max_life,a.level,a.damage_shield_absorb,a.global_speed
        M.event("state",{unit=id(a),hp=a.life,maxhp=a.max_life,shield=a.damage_shield_absorb or 0,
            speed=a.global_speed,level=a.level})
    end
end
function bridge.action(p,cost)
    if not game.level or game.creating_player or (cost and cost<=0) then return end
    M.actions=M.actions+1
    if M.enabled then
        if M.dirty then M.dirty=nil bridge.trace("profile",p) end
        local q=p.inven[p.INVEN_QUIVER]
        local ammo=q and q[1] and q[1].combat
        M.event("action",{x=p.x,y=p.y,hp=p.life,maxhp=p.max_life,xp=p.exp,energy=cost or game.energy_to_act,combat=not not p.in_combat,
            ammo=ammo and ammo.shots_left,stamina=p.stamina,shield=p.damage_shield_absorb or 0,
            air=p.air and p.air<p.max_air and p.air or nil,
            verb=p.running and "move" or p.resting and "rest" or M.verb or (bridge.fastRun and "energy" or "manual")})
    end
    M.verb=nil
end
M.lines={}
M.lineSeq=0
function bridge.log(line)
    if not line or line=="" then return end
    local s=V.clean(line)
    M.lineSeq=M.lineSeq+1
    M.lines[#M.lines+1]=s
    if #M.lines>18 then table.remove(M.lines,1) end
end
return M

