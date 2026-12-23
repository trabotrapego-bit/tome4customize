-- TE4 - T-Engine 4; GPLv3 or later (as engine/interface/ActorProject.lua).
--
-- Experimental cache for terrain-only circle geometry. It is enabled only
-- with TE4_RANGE_CACHE=terrain. The result is revalidated against every
-- distinct terrain cell consulted by the FOV algorithm before reuse.
-- A live entity, custom check or blocker is never bypassed.
local M = {}
local map_ref = setmetatable({}, {__mode="v"})
local slots, prev_w, prev_h, prev_shape, prev_algorithm, prev_perm, prev_vision = {}
local hits, misses, invalid, custom = 0, 0, 0, 0
local max_slots, max_points = 128, 512

-- Return nil for custom behaviour. Otherwise compute exactly the stock
-- actorless Map:checkEntity/Entity:check/Grid:block_move + pass_projectile
-- answer, with no game callback or mutable cached reference.
local function readTerrain(tiles,index,terrain)
    local tile = tiles[index]
    if not tile then return false end
    if type(tile) ~= "table" or getmetatable(tile) then return nil end
    local g = tile[terrain]
    if not g then return false end
    if type(g) ~= "table" then return nil end
    return g
end

local function gridOpacity(g,grid_class,stockcheck,stockblock)
    if not g then return false end
    local mt = getmetatable(g)
    if type(mt) ~= "table" or not rawequal(rawget(mt,"__index"),grid_class)
        or g.check ~= stockcheck then return nil end
    local block = g.block_move
    if type(block) == "function" then
        if block ~= stockblock then return nil end
        block = g.door_opened or g.does_block_move
    end
    if not block then return false end
    local pass = g.pass_projectile
    if type(pass) == "function" then return nil end
    return not pass
end

local function plainClassChain(c)
    for i=1,8 do
        local mt = getmetatable(c)
        if not mt then return true end
        if type(mt) ~= "table" then return false end
        c = rawget(mt,"__index")
        if not c then return true end
        if type(c) ~= "table" then return false end
    end
    return false
end

function M.collect(fov,map,grid_class,stockcheck,stockblock,terrain,x,y,radius,blocker,addGrid)
    local shape,algorithm,perm,vision = fov.projection_terrain_settings()
    if shape == nil then return false end
    if not grid_class or not stockcheck or not stockblock or not plainClassChain(grid_class) then return false end
    if radius < 2 or radius > 12 or radius % 1 ~= 0 or x % 1 ~= 0 or y % 1 ~= 0 then return false end
    local tiles,w,h = map.map,map.w,map.h
    if type(tiles) ~= "table" or getmetatable(tiles) then return false end
    if not rawequal(map_ref[1],map) or prev_w ~= w or prev_h ~= h or prev_shape ~= shape
        or prev_algorithm ~= algorithm or prev_perm ~= perm or prev_vision ~= vision then
        map_ref[1],prev_w,prev_h,prev_shape,prev_algorithm,prev_perm,prev_vision = map,w,h,shape,algorithm,perm,vision
        slots = {}
    end
    local hash = ((x+1)*17 + (y+1)*37 + radius*53) % max_slots
    local e = slots[hash]
    if e and e.x == x and e.y == y and e.radius == radius then
        local current = true
        -- A shared floor/wall entity can occupy many map cells. Verify all
        -- cell identities, then check each distinct entity once; direct
        -- property mutation without map revision still invalidates the result.
        for idx,g in pairs(e.checked) do
            if not rawequal(readTerrain(tiles,idx,terrain),g) then
                current = false
                break
            end
        end
        if current then
            for g,opaque in pairs(e.static) do
                if gridOpacity(g,grid_class,stockcheck,stockblock) ~= opaque then
                    current = false
                    break
                end
            end
        end
        if current then
            hits = hits + 1
            for i = 1,#e.points,2 do addGrid(e.points[i],e.points[i+1]) end
            return true
        end
        invalid = invalid + 1
    end
    misses = misses + 1
    local checked,static,points,cacheable,checked_count,dynamic = {},{},{},true,0,false
    fov.calc_circle(x,y,w,h,radius,function(_,px,py)
        -- Native calc_circle performs bounds checks before calling this.
        local idx = px + py*w
        if dynamic then return blocker(_,px,py) end
        local g = readTerrain(tiles,idx,terrain)
        local opacity
        if g ~= nil then
            opacity = static[g]
            if opacity == nil then
                opacity = gridOpacity(g,grid_class,stockcheck,stockblock)
                if opacity ~= nil then static[g] = opacity end
            end
        end
        if opacity == nil then
            dynamic = true
            cacheable = false
            return blocker(_,px,py)
        end
        if cacheable and checked[idx] == nil then
            checked[idx] = g
            checked_count = checked_count + 1
        end
        return opacity
    end,function(_,px,py)
        addGrid(px,py)
        if cacheable and #points < 2*max_points then
            points[#points+1],points[#points+2]=px,py
        else cacheable=false end
    end,nil)
    if cacheable and checked_count <= max_points then
        slots[hash] = {x=x,y=y,radius=radius,checked=checked,static=static,points=points}
    else
        slots[hash] = nil
        custom = custom + 1
    end
    return true
end

function M.stats()
    return hits, misses, invalid, custom
end
return M
