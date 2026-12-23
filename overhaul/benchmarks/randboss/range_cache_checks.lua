-- Can be run against the actual core.fov or standalone harness (global fov).
local fov = (core and core.fov) or fov
assert(fov and fov.projection_geometry_cache, "range cache unavailable")
local cache = fov.projection_geometry_cache
local function preseed()
    return {[3]={[0]=true}, [17]={[2]=true}, [0]={[5]=true}}
end
local function signature(g)
    local parts = {}
    for x, ys in pairs(g) do
        parts[#parts+1] = "["..x
        for y, value in pairs(ys) do
            parts[#parts+1] = tostring(y)..":"..tostring(value)
        end
        parts[#parts+1] = "]"
    end
    return table.concat(parts,",")
end
local function collect(kind, x, y, w, h, r, sx, sy, dx, dy, angle, blocker, seeded)
    local g = seeded and preseed() or {}
    if kind == 0 then fov.collect_circle(x,y,w,h,r,blocker,g,nil)
    else fov.collect_beam_any_angle(x,y,w,h,r,angle,sx,sy,dx,dy,blocker,g,nil) end
    return g
end
local function compare_case(kind, x,y,w,h,r,sx,sy,dx,dy,angle,seeded)
    cache(false,true)
    local reference = signature(collect(kind,x,y,w,h,r,sx,sy,dx,dy,angle,nil,seeded))
    cache(true,true)
    local first = collect(kind,x,y,w,h,r,sx,sy,dx,dy,angle,nil,seeded)
    assert(reference==signature(first), "miss differs from old")
    first[0]=nil; first[17] = {[999]=true}
    local replay = signature(collect(kind,x,y,w,h,r,sx,sy,dx,dy,angle,nil,seeded))
    assert(reference==replay, "hit differs or shared mutation escaped")
    local hits,misses,overflows=cache()
    if r>=2 and r<=12 and overflows==0 then assert(hits==1 and misses==1, "expected one hit/miss") end
end
local count=0
-- Fresh nested tables and exact pairs iteration sequence, clipped edges,
-- all shapes and both FOV algorithms, different starts/directions.
for shape=0,7 do
    fov.set_vision_shape_base(shape)
    for algorithm=0,1 do
        fov.set_algorithm_base(algorithm)
        for _, geo in ipairs{{0,0,23,19},{11,9,23,19},{22,18,23,19},{4,3,8,7}} do
            for _,r in ipairs{1,2,4,7,12,16} do
                for kind=0,1 do
                    for _,seeded in ipairs{false,true} do
                        compare_case(kind,geo[1],geo[2],geo[3],geo[4],r,geo[1]-1,geo[2]-2,2.5,5,75,seeded)
                        count=count+1
                    end
                end
            end
        end
    end
end
-- Dynamic blocker callback must run as often and in the same order as old.
local calls, block_x={}, 9
local function blocker(_,x,y) calls[#calls+1]=x..":"..y; return x==block_x end
fov.set_vision_shape_base(0); fov.set_algorithm_base(0)
for _,kind in ipairs{0,1} do
    for _,block in ipairs{9,12} do
        block_x=block
        cache(false,true)
        calls={}
        local expected=signature(collect(kind,12,11,27,22,6,12,11,5,2,80,blocker,true))
        local expected_calls=table.concat(calls,",")
        cache(true,true)
        -- populate matching transparent geometry before blocked query
        collect(kind,12,11,27,22,6,12,11,5,2,80,nil,true)
        local hits,misses=cache()
        for i=1,2 do
            calls={}
            assert(signature(collect(kind,12,11,27,22,6,12,11,5,2,80,blocker,true))==expected)
            assert(table.concat(calls,",")==expected_calls)
            local nh,nm=cache(); assert(nh==hits and nm==misses)
        end
    end
end
-- Changing global FOV settings must not reuse stale geometry.
cache(true,true)
for shape=0,7 do
    fov.set_vision_shape_base(shape)
    for algorithm=0,1 do
        fov.set_algorithm_base(algorithm)
        for _,p in ipairs{0.0,0.15,0.45} do
            fov.set_permissiveness_base(p)
            for _,v in ipairs{0.1,0.3,0.5} do
                fov.set_actor_vision_size_base(v)
                local enabled=signature(collect(0,11,9,23,19,5,0,0,0,0,0,nil,true))
                cache(false)
                local disabled=signature(collect(0,11,9,23,19,5,0,0,0,0,0,nil,true))
                cache(true)
                assert(enabled==disabled)
            end
        end
    end
end
print("range_cache_equivalence",count,"cases plus live blocker/order and global settings tests")
-- Synthetic repeated-radius workload: actual engine FOV collector + LuaJIT,
-- with fresh output table on every call; run only explicitly as benchmark.
if _G.RANGE_CACHE_TIMINGS then
    fov.set_vision_shape_base(0); fov.set_algorithm_base(0)
    fov.set_permissiveness_base(0); fov.set_actor_vision_size_base(.35)
    local function timing(kind, repeat_per_origin, enabled, n,radius)
        cache(enabled,true); collectgarbage()
        local start=os.clock()
        for i=1,n do
            local k=math.floor((i-1)/repeat_per_origin)
            local x,y=5+k%16,5+math.floor(k/16)%10
            collect(kind,x,y,31,21,radius,x,y,6,4,75,nil,false)
        end
        local elapsed=(os.clock()-start)*1000
        local hits,misses,overflow=cache()
        print("range_cache_timing",kind,repeat_per_origin,radius,enabled,elapsed,hits,misses,overflow)
    end
    for _,kind in ipairs{0,1} do
        for _,radius in ipairs{3,6,10} do
            for _,reuse in ipairs{1,3,6} do
                for pass=1,3 do
                    timing(kind,reuse,pass%2==0,15000,radius)
                    timing(kind,reuse,pass%2~=0,15000,radius)
                end
            end
        end
    end
end
