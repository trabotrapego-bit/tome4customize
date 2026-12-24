-- Non-mutating geometry and reaction microbenchmarks for the fixed fixture.
-- GPL-3.0-or-later
local md5=require "md5"
local clock=core.game.fixtureClock
local function geometry(log)
    local out={}
    local count=0
    for shape=0,7 do
        core.fov.set_vision_shape_base(shape)
        for x=-3,3 do for y=-3,3 do for dx=-8,8 do for dy=-8,8 do
            local a,b=core.fov.distance(x,y,x+dx/2,y+dy/2),core.fov.distance(x,y,x+dx/2,y+dy/2,true)
            out[#out+1]=("%.17g,%.17g"):format(a,b)
            count=count+1
        end end end end
        for n=1,4 do
            core.fov.calc_circle(14+n,13,32,32,6+n,function(_,x,y) return x%7==0 and y%5==0 end,
                function(_,x,y,dx,dy,sq) out[#out+1]=table.concat({x,y,dx,dy,sq},",") end,nil)
        end
    end
    core.fov.set_vision_shape_base(0)
    log("GEOMETRY_CHECK",count,#out,md5.sumhexa(table.concat(out,"|")))
    local opaque=function(_,x,y) return x%11==0 and y%7==0 end
    local calls=0
    local function seen(_,x,y,dx,dy,sq) calls=calls+1 end
    for trial=1,5 do
        calls=0
        local start=clock()
        for i=1,1000 do core.fov.calc_circle(15,15,32,32,12,opaque,seen,nil) end
        log("GEOMETRY_BENCH",trial,calls,clock()-start)
    end
end

local function reaction(log, roster)
    local Actor=require "mod.class.Actor"
    local fast=Actor.__fast_saturated_reaction
    if fast==nil then return end
    local n=#roster
    local counts={}
    for _,enabled in ipairs({false,true,false,true,false,true}) do
        Actor.__fast_saturated_reaction=enabled
        local s=0
        local start=clock()
        for i=1,n do for j=1,math.min(n,100) do s=s+roster[i]:reactionToward(roster[j]) end end
        log("REACTION_BENCH",enabled,n*math.min(n,100),s,clock()-start)
        counts[#counts+1]=s
    end
    assert(counts[1]==counts[2] and counts[1]==counts[3] and counts[1]==counts[4] and counts[1]==counts[5] and counts[1]==counts[6])
    -- Exact directed comparison, including the opposite perspective.
    local expected={}
    Actor.__fast_saturated_reaction=false
    for i=1,n do for j=1,n do expected[(i-1)*n+j]=roster[i]:reactionToward(roster[j]) end end
    Actor.__fast_saturated_reaction=true
    for i=1,n do for j=1,n do assert(expected[(i-1)*n+j]==roster[i]:reactionToward(roster[j])) end end
    local function dummy(f,fields)
        local a=setmetatable({faction=f,name=f}, {__index=Actor})
        for k,v in pairs(fields or {}) do a[k]=v end
        return a
    end
    local a,b=dummy("arena-1"),dummy("arena-2")
    local prop_count,reflect_count=0,0
    local attr=require("engine.Entity").attr
    local cases={{a,b},{b,a},{a,a},{dummy("arena-1",{hates_everybody=1}),b},
        {a,dummy("arena-2",{hated_by_everybody=1})},
        {dummy("arena-1",{hates_arcane=1}),dummy("arena-2",{has_arcane_knowledge=1})},
        {dummy("arena-1",{hates_antimagic=1}),dummy("arena-2",{forbid_arcane=1})},
        {dummy("arena-2",{summoner=a}),b},{a,dummy("arena-1",{summoner=b,hated_by_summoner=1})},
        {dummy("arena-1",{reaction_actor={["arena-2"]=140}}),b},
        {a,dummy("arena-2",{reactionToward=function() reflect_count=reflect_count+1 return 9 end})},
        {a,dummy("arena-2",{attr=function(self,key) prop_count=prop_count+1 return attr(self,key) end})}}
    for _,pair in ipairs(cases) do
        Actor.__fast_saturated_reaction=false
        prop_count,reflect_count=0,0
        local result=pair[1]:reactionToward(pair[2])
        local props,refs=prop_count,reflect_count
        Actor.__fast_saturated_reaction=true
        prop_count,reflect_count=0,0
        assert(result==pair[1]:reactionToward(pair[2]) and props==prop_count and refs==reflect_count,"reaction variant mismatch")
    end
    Actor.__fast_saturated_reaction=fast
    log("REACTION_CHECK",n*n,#cases,"PASS")
end
local function checker(log)
    local Map=require "engine.Map"
    if not Map.refreshEntityChecker then return end
    local fast=Map.__fast_entity_checkers
    local slots={Map.ACTOR,Map.TERRAIN,Map.PROJECTILE,Map.TRAP,Map.OBJECT,Map.TRIGGER,9000}
    local function fake()
        return setmetatable({w=1,h=1,map={[0]={}},_check_entities={},_check_entities_store={}}, {__index=Map})
    end
    local map=fake()
    local order={}
    local items={}
    for i,k in ipairs(slots) do items[k]={check=function(self,what,x,y,stop) order[#order+1]=k if stop==k then return k end end} end
    local function fill(mask)
        local t={}
        for i,k in ipairs(slots) do if math.floor(mask/2^(i-1))%2==1 then t[k]=items[k] end end
        map.map[0]=t
    end
    for mask=0,127 do
        fill(mask)
        for _,stop in ipairs({0,unpack(slots)}) do
            Map.__fast_entity_checkers=false
            map:refreshEntityChecker(0,0)
            order={}
            local expected=map:checkAllEntities(0,0,"test",stop)
            local sequence=table.concat(order,",")
            Map.__fast_entity_checkers=true
            map:refreshEntityChecker(0,0)
            order={}
            local actual=map:checkAllEntities(0,0,"test",stop)
            assert(expected==actual and sequence==table.concat(order,","),"checker order mismatch")
        end
    end
    -- Compare against the specified order, not solely the legacy path
    -- (which used the same invalid comparator as the accelerated path).
    local ranks={Map.ACTOR, Map.TERRAIN, Map.PROJECTILE, Map.TRAP, Map.OBJECT, 9000, Map.TRIGGER}
    for _,k in ipairs(ranks) do assert(not Map.searchOrderSort(k,k),"layer comparator is reflexive") end
    local canonical=table.concat(ranks,",")
    local permutations=0
    local function permute(a, i)
        if i>#a then
            local v={unpack(a)}
            table.sort(v,Map.searchOrderSort)
            assert(table.concat(v,",")==canonical,"layer sort depends on insertion order")
            map.map[0]={}
            for _,k in ipairs(a) do map.map[0][k]=items[k] end
            for _,enabled in ipairs({false,true}) do
                Map.__fast_entity_checkers=enabled
                map:refreshEntityChecker(0,0)
                order={}
                assert(map:checkAllEntities(0,0,"test",0)==nil and table.concat(order,",")==canonical,
                    "layer callback order depends on insertion order")
                order={}
                assert(map:checkAllEntities(0,0,"test",Map.TRAP)==Map.TRAP and
                    table.concat(order,",")==table.concat({Map.ACTOR,Map.TERRAIN,Map.PROJECTILE,Map.TRAP},","),
                    "layer callback short-circuit order incorrect")
            end
            permutations=permutations+1
        else
            for j=i,#a do
                a[i],a[j]=a[j],a[i]; permute(a,i+1); a[i],a[j]=a[j],a[i]
            end
        end
    end
    permute({unpack(ranks)},1)
    assert(permutations==5040)
    log("CHECKER_ORDER_PERMUTATIONS",permutations,"PASS")
    log("CHECKER_CHECK",128*8,"PASS")
    fill(2) -- terrain only; remove the unknown-layer fallback case above
    for _,enabled in ipairs({false,true,false,true,false,true}) do
        Map.__fast_entity_checkers=enabled
        local start=clock()
        for i=1,100000 do
            -- Cycle between the same small layer combinations as movement.
            map.map[0][Map.ACTOR]=(i%2==0) and items[Map.ACTOR] or nil
            map:refreshEntityChecker(0,0)
        end
        log("CHECKER_BENCH",enabled,100000,clock()-start)
    end
    Map.__fast_entity_checkers=fast
end
return {geometry=geometry,reaction=reaction,checker=checker}
