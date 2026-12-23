-- Exact projection grid/order, target resolution and empty tactic regression.
-- GPL-3.0-or-later
local clock=core.game.fixtureClock
local Target=require "engine.Target"
local ActorProject=require "engine.interface.ActorProject"
local ActorAI=require "mod.class.interface.ActorAI"
local Map=require "engine.Map"
local DamageType=require "engine.DamageType"
local function digest(g)
    local out={}
    for x,ys in pairs(g) do
        for y,v in pairs(ys) do out[#out+1]=x..":"..y..":"..tostring(v) end
    end
    return table.concat(out,"|")
end
local function grids(kind,native,x,y,r,opaque,g)
    local function add(_,px,py)
        if not g[px] then g[px]={} end
        g[px][py]=true
    end
    if kind=="ball" then
        if native then core.fov.collect_circle(x,y,32,32,r,opaque,g,nil)
        else core.fov.calc_circle(x,y,32,32,r,opaque,add,nil) end
    else
        if native then core.fov.collect_beam_any_angle(x,y,32,32,r,55,x-2,y-2,2,2,opaque,g,nil)
        else core.fov.calc_beam_any_angle(x,y,32,32,r,55,x-2,y-2,2,2,opaque,add,nil) end
    end
    return g
end
local function geometry(log)
    if not core.fov.collect_circle then return end
    local count=0
    for shape=0,7 do
        core.fov.set_vision_shape_base(shape)
        for _,kind in ipairs(shape==7 and {"ball"} or {"ball","cone"}) do
            for _,pos in ipairs({{0,0},{1,15},{15,15},{31,31}}) do
                for _,r in ipairs({1,3,6,10}) do
                    local function check(native)
                        local seq={}
                        local function opaque(_,x,y)
                            seq[#seq+1]=x..":"..y
                            return x%7==0 and y%5==0
                        end
                        local g=grids(kind,native,pos[1],pos[2],r,opaque,{[2]={[3]=true},[6]={[7]=true}})
                        return digest(g),table.concat(seq,"|")
                    end
                    local a,b=check(false)
                    local c,d=check(true)
                    assert(a==c and b==d,"projection grid order or opaque call mismatch "..shape.." "..kind)
                    count=count+1
                end
            end
        end
    end
    core.fov.set_vision_shape_base(0)
    for _,kind in ipairs({"ball","cone"}) do
        for _,pos in ipairs({{0,0},{15,15},{31,31}}) do
            local a=grids(kind,false,pos[1],pos[2],9,function() return false end,{})
            local b=grids(kind,true,pos[1],pos[2],9,nil,{})
            assert(digest(a)==digest(b),"transparent projection mismatch")
            count=count+1
        end
    end
    log("PROJECTION_GRID_CHECK",count,"PASS")
    for _,kind in ipairs({"ball","cone"}) do
        local last
        for _,transparent in ipairs({false,true}) do
            local opaque=transparent and function() return false end or function(_,x,y) return x%17==0 and y%7==0 end
            for _,native in ipairs({false,true,false,true,false,true}) do
                local block=opaque
                if native and transparent then block=nil end
                local start=clock()
                for i=1,1000 do last=grids(kind,native,15,15,10,block,{}) end
                log("PROJECTION_GRID_BENCH",kind,transparent,native,1000,clock()-start,#digest(last))
            end
        end
    end
end
local function targeting(log)
    local fast=Target.__fast_resolved_targets
    local function equal(a,b)
        for k,v in pairs(a) do assert(b[k]==v,"changed target field "..tostring(k)) end
        for k,v in pairs(b) do assert(a[k]==v,"added target field "..tostring(k)) end
        local ak,bk={},{}
        for k in pairs(a) do ak[#ak+1]=k end
        for k in pairs(b) do bk[#bk+1]=k end
        assert(#ak==#bk)
        for i=1,#ak do assert(ak[i]==bk[i],"target field iteration order changed") end
    end
    local raw,resolved={},{}
    local n=0
    for _,kind in ipairs({"hit","bolt","beam","ball","cone","widebeam","triangle","wall","beam+ball","unknown"}) do
        for _,flag in ipairs({true,false,0,100}) do
            local t={type=kind,range=9,radius=4,halflength=2,selffire=flag,friendlyfire=flag,tri_points={1,2,3},tri_src="center",test_extra=5}
            -- The triangle points table is a shallow-copy field.
            Target.__fast_resolved_targets=false
            local a=Target:getType(t)
            Target.__fast_resolved_targets=true
            equal(a,Target:getType(t))
            raw[#raw+1]=t
            resolved[#resolved+1]=a
            for _,mutation in ipairs({"none","range","radius","type","block_path","friendlyfire"}) do
                local c=table.clone(a)
                if mutation=="range" or mutation=="block_path" then c[mutation]=nil
                elseif mutation=="radius" then c.radius=6
                elseif mutation=="type" then c.type="wall"
                elseif mutation=="friendlyfire" then c.friendlyfire=false end
                Target.__fast_resolved_targets=false
                local expected=Target:getType(c)
                Target.__fast_resolved_targets=true
                equal(expected,Target:getType(c))
                n=n+1
            end
        end
    end
    -- Custom defaults and handlers must still take effect on resolved tables.
    local calls=0
    Target.defaults.__fixture_new_default=17
    Target.types_def.ball_fixture=function(dest,src) calls=calls+1 dest.__fixture_custom=1 end
    local t=table.clone(resolved[1]) t.type="ball_fixture" t.radius=2
    Target.__fast_resolved_targets=false
    local a=Target:getType(t)
    Target.__fast_resolved_targets=true
    equal(a,Target:getType(t))
    assert(calls==2)
    Target.defaults.__fixture_new_default=nil Target.types_def.ball_fixture=nil
    -- Hex wall normalization deliberately doubles halflength each time.
    local prev_hex=is_hex
    is_hex=1
    core.fov.set_vision_shape_base(7)
    Target.__fast_resolved_targets=false
    local wall=Target:getType({type="wall",halflength=2})
    local a2=Target:getType(wall)
    Target.__fast_resolved_targets=true
    equal(a2,Target:getType(wall))
    is_hex=prev_hex
    core.fov.set_vision_shape_base(0)
    log("TARGET_TYPE_CHECK",n+2,"PASS")
    for _,set in ipairs({{"raw",raw},{"resolved",resolved}}) do
        for _,enabled in ipairs({false,true,false,true,false,true}) do
            Target.__fast_resolved_targets=enabled
            local start=clock()
            local a
            for i=1,20000 do a=Target:getType(set[2][1+(i%#set[2])]) end
            log("TARGET_TYPE_BENCH",set[1],enabled,20000,clock()-start,a.range)
        end
    end
    Target.__fast_resolved_targets=fast
end
local function tactics(log,roster)
    local fast=ActorAI.__fast_empty_tactic_targets
    local actor=roster[1]
    local calls=0
    local dummy={ai_target={},combatGetResistPen=function() calls=calls+1 return 10 end}
    for _,enabled in ipairs({false,true}) do
        ActorAI.__fast_empty_tactic_targets=enabled
        local a,b,c=actor:aiTacticEffectValues({},DamageType.FIRE,1,nil,1,1)
        assert(a==0 and b==0 and c==0)
        calls=0
        a,b,c=ActorAI.aiTacticEffectValues(dummy,{},DamageType.FIRE,1,nil,1,1)
        assert(a==0 and b==0 and c==0 and calls==1)
    end
    local expected={}
    for _,enabled in ipairs({false,true}) do
        ActorAI.__fast_empty_tactic_targets=enabled
        for i,targets in ipairs({{},actor,{actor,roster[2],roster[3]}}) do
            local a,b,c=actor:aiTacticEffectValues(targets,1,1,nil,1,1)
            if not enabled then expected[i]={a,b,c} else assert(a==expected[i][1] and b==expected[i][2] and c==expected[i][3]) end
        end
    end
    log("TACTIC_EMPTY_CHECK","PASS")
    for _,enabled in ipairs({false,true,false,true,false,true}) do
        ActorAI.__fast_empty_tactic_targets=enabled
        local empty={}
        local start=clock()
        for i=1,50000 do actor:aiTacticEffectValues(empty,DamageType.FIRE,1,nil,1,1) end
        log("TACTIC_EMPTY_BENCH",enabled,50000,clock()-start)
    end
    ActorAI.__fast_empty_tactic_targets=fast
end
local function terrain(log)
    local Grid=require "mod.class.Grid"
    local fast=Grid.__fast_actorless_block
    local count=0
    for _,door in ipairs({false,true,"OPEN"}) do
        for _,wall in ipairs({false,true,0,1,"BLOCK"}) do
            for _,act in ipairs({false,true}) do
                for _,couldpass in ipairs({false,true}) do
                    local g={door_opened=door,does_block_move=wall}
                    Grid.__fast_actorless_block=false
                    local a=Grid.block_move(g,1,1,nil,act,couldpass)
                    Grid.__fast_actorless_block=true
                    local b=Grid.block_move(g,1,1,nil,act,couldpass)
                    assert(a==b)
                    count=count+1
                end
            end
        end
    end
    local g={door_opened=false}
    Grid.__fast_actorless_block=false
    local a=Grid.block_move(g,1,1,nil)
    Grid.__fast_actorless_block=true
    assert(a==Grid.block_move(g,1,1,nil))
    log("ACTORLESS_BLOCK_CHECK",count+1,"PASS")
    local map=game.level.map
    local coords={}
    for y=0,map.h-1 do for x=0,map.w-1 do
        local g=map(x,y,Map.TERRAIN)
        if g and g.block_move==Grid.block_move then coords[#coords+1]={x,y,g} end
    end end
    assert(#coords>0)
    for _,enabled in ipairs({false,true,false,true,false,true}) do
        Grid.__fast_actorless_block=enabled
        local start=clock()
        local blocked=0
        for i=1,50000 do
            local c=coords[1+i%#coords]
            if map:checkEntity(c[1],c[2],Map.TERRAIN,"block_move") then blocked=blocked+1 end
        end
        log("ACTORLESS_BLOCK_BENCH",enabled,50000,#coords,blocked,clock()-start)
    end
    Grid.__fast_actorless_block=fast
end
local function run(log,roster)
    geometry(log)
    targeting(log)
    tactics(log,roster)
    terrain(log)
end
return run
