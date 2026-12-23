-- Shared immutable geometry for bolt/trail/charge particle families.
-- Cache only deterministic map-scale constants; RNG is called separately for
-- every particle and every emitter, maintaining independent trails and colours.
local M = {}
local cache, count = {}, 0

local function geometry(w, h, mode)
    local by_mode = cache[mode]
    if not by_mode then by_mode = {} cache[mode] = by_mode end
    local key = w .. ":" .. h
    local g = by_mode[key]
    if g then return g end
    if count >= 32 then
        cache, count = {}, 0
        by_mode = {} cache[mode] = by_mode
    end
    local sradius = (0 + 0.5) * (w + h) / 2
    local divisor = mode == "trail" and 2 or mode == "tight" and 6 or 4
    g = {
        radius = sradius, limit = sradius / divisor,
        start = mode == "trail" and 0.1 or 0,
        velocity = mode == "charge" and sradius / 2 / 24 or sradius / 2 / 6,
        life = mode == "charge" and 2 or 6,
        size = mode == "charge" and 12 or 3,
    }
    by_mode[key] = g
    count = count + 1
    return g
end

function M.make(w, h, mode, palette, missing_blue)
    local g = geometry(w, h, mode)
    local trail, charge = mode == "trail", mode == "charge"

    local function sample()
        local ad = rng.float(0, 360)
        local a = math.rad(charge and ad + 180 or ad)
        local r = rng.float(g.start, g.limit)
        local x, y = r * math.cos(a), r * math.sin(a)
        -- Historical draw is retained, including palettes which do not use it.
        local static = rng.percent(40)
        local life = trail and 3 + 9 * (g.radius - r) / g.radius or g.life
        local dir, vel = trail and 0 or a, trail and 0 or g.velocity
        local red, rv, ra, green, gv, ga, blue, bv, ba, alpha, av, aa = palette(static)
        return 1, life, g.size, 0, 0,
            x, 0, 0, y, 0, 0, dir, 0, 0, vel, 0, 0,
            red, rv, ra, green, gv, ga, blue, bv, ba, alpha, av, aa
    end

    return {
        generator = function()
            local trail, life, size, sizev, sizea, x, xv, xa, y, yv, ya,
                dir, dirv, dira, vel, velv, vela, r, rv, ra, g, gv, ga, b, bv, ba, a, av, aa = sample()
            local p = {
                trail=trail, life=life, size=size, sizev=sizev, sizea=sizea,
                x=x, xv=xv, xa=xa, y=y, yv=yv, ya=ya,
                dir=dir, dirv=dirv, dira=dira, vel=vel, velv=velv, vela=vela,
                r=r, rv=rv, ra=ra, g=g, gv=gv, ga=ga, b=b, bv=bv, ba=ba,
                a=a, av=av, aa=aa,
            }
            if missing_blue then p.bv, p.ba = nil, nil end
            return p
        end,
        generator_packed_v1 = sample,
    }
end
return M
