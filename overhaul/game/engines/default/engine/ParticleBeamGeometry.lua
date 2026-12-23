-- TE4 - T-Engine4; GPL-3.0-or-later, as engine/Particles.lua.
-- Shared immutable ray geometry. Each Lua VM (main or particle worker) keeps
-- its own small cache. No actor, emitter, random sample or frame is retained.
local M = {}
local slots = {}
local hits, misses = 0, 0
local floor, ceil, sqrt, atan2 = math.floor, math.ceil, math.sqrt, math.atan2
local rad, cos, sin = math.rad, math.cos, math.sin
local count = 128

local function keyable(n)
    return type(n) == "number" and n == n and n >= -1000000 and n <= 1000000
end

local function same(a,b)
    -- atan2 and ray multiplication distinguish positive and negative zero.
    return a == b and (a ~= 0 or 1/a == 1/b)
end

function M.ray(tx,ty,w,h,sides)
    local slot, e
    if keyable(tx) and keyable(ty) and keyable(w) and keyable(h) then
        slot = (floor(tx)*31 + floor(ty)*47 + floor(w)*53 + floor(h)*61) % count
        e = slots[slot]
        if e and same(e.tx,tx) and same(e.ty,ty) and same(e.w,w) and same(e.h,h) then
            hits = hits + 1
        else e = nil end
    end
    if not e then
        misses = misses + 1
        local tiles = ceil(sqrt(tx*tx+ty*ty))
        local px = tx * w
        local py = ty * h
        local dir = atan2(py,px)
        local size = sqrt(px*px+py*py)
        e = {tx=tx,ty=ty,w=w,h=h,tiles=tiles,dir=dir,size=size,ca=cos(dir),sa=sin(dir)}
        if slot then slots[slot] = e end
    end
    if sides and not e.minus_cos then
        local minus_a = e.dir + rad(-90)
        local plus_a = e.dir + rad(90)
        e.minus_cos, e.minus_sin = cos(minus_a), sin(minus_a)
        e.plus_cos, e.plus_sin = cos(plus_a), sin(plus_a)
    end
    -- Return scalar values, never the shared record.
    return e.tiles,e.dir,e.size,e.ca,e.sa,e.minus_cos,e.minus_sin,e.plus_cos,e.plus_sin
end

local cos_rad, sin_rad = {}, {}
for i = -3,3 do
    local a = rad(i)
    cos_rad[i], sin_rad[i] = cos(a), sin(a)
end
-- Jitter indices are exact integer RNG samples; callers only read them.
function M.jitter(i) return cos_rad[i],sin_rad[i] end
-- Shared 13 phase values (0..12), for all stock breath materials.
-- Cache the closure rather than exposing its mutable arrays to emitters.
local breath_slots, breath_count = {}, 32
function M.breath(radius,w,h)
    local slot,e
    if keyable(radius) and keyable(w) and keyable(h) then
        slot = (floor(radius)*31 + floor(w)*53 + floor(h)*61) % breath_count
        e = breath_slots[slot]
        if e and not (same(e.radius,radius) and same(e.w,w) and same(e.h,h)) then e = nil end
    end
    if not e then
        local sradius = (radius + 0.5) * (w + h) / 2
        local mins,maxs,sizes = {},{},{}
        for nb = 0,12 do
            local vel = sradius * ((24 - nb * 1.4) / 24) / 12
            mins[nb],maxs[nb],sizes[nb] = vel * 0.6, vel * 1.2, 12 - (12 - nb) * 0.7
        end
        -- Preserve original expressions even for an unusual caller state.
        local function frame(nb)
            if mins[nb] ~= nil then return mins[nb],maxs[nb],sizes[nb] end
            local vel = sradius * ((24 - nb * 1.4) / 24) / 12
            return vel * 0.6, vel * 1.2, 12 - (12 - nb) * 0.7
        end
        e = {radius=radius,w=w,h=h,frame=frame}
        if slot then breath_slots[slot] = e end
    end
    return e.frame
end

-- House and sun emitters advance by two integer degrees and wrap after
-- emission; 361/362 are valid on the initial phase. Retain the exact
-- cos(rad(i)) once per finite integer phase, never round a sampled angle.
local phase_cos = {}
function M.phaseCos(i)
    if type(i) == "number" and i >= 0 and i <= 362 and i == floor(i) then
        local c = phase_cos[i]
        if c == nil then c = cos(rad(i)); phase_cos[i] = c end
        return c
    end
    return cos(rad(i))
end

function M.stats() return hits,misses end
return M
