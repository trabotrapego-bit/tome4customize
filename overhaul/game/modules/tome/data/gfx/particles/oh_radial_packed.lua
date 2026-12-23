-- ToME4 Overhaul. GPL-3.0-or-later.
-- Shared deterministic geometry helpers for packed particle generators.
-- Only constant geometry is shared; every sample still draws its own RNG.
-- No global emitter state, cached colours, or sampled trajectories.
local M = {}
local cos, sin, rad = math.cos, math.sin, math.rad
local cs, sn, radians = {}, {}, {}
for i=0,450 do
    local a=rad(i)
    radians[i]=a
    if i<=360 then cs[i],sn[i]=cos(a),sin(a) end
end
function M.intAngle(ad)
    return radians[ad],radians[ad+90],cs[ad],sn[ad]
end
function M.intRad(ad)
    return radians[ad]
end
function M.originFloat(low,high)
    local a=rad(rng.float(low,high))
    -- Retain the sign of zero, as the original per-component expression did.
    return 0*cos(a),0*sin(a),a
end
function M.radiusFloat(low,high)
    local a=rad(rng.float(0,360))
    local r=rng.float(low,high)
    return r*cos(a),r*sin(a),a,r
end
local size_curve={}
for i=0,12 do size_curve[i]=12-(12-i)*0.7 end
M.originSizes=size_curve
-- At most 128 exact radius/divisor combinations per worker VM. The arrays
-- are immutable after publication. Clearing the lookup only releases the
-- cache references; existing emitters retain their own curve safely.
local curves, curve_count={},0
function M.originVelocityCurve(sradius,divisor)
    local by_radius=curves[divisor]
    local ret=by_radius and by_radius[sradius]
    if ret then return ret end
    if curve_count>=128 then
        curves,curve_count={},0
        by_radius=nil
    end
    if not by_radius then
        by_radius={}
        curves[divisor]=by_radius
    end
    ret={}
    for i=0,12 do ret[i]=sradius*((24-i*1.4)/24)/divisor end
    by_radius[sradius]=ret
    curve_count=curve_count+1
    return ret
end
-- The named fallback uses the same sample; older native engines can still
-- consume the documented table ABI. Missing legacy fields are numeric zero
-- in the native decoder.
function M.definition(sample, blend_mode)
    return {
        blend_mode=blend_mode,
        generator_packed_v1=sample,
        generator=function(slot)
            local trail,life,size,sizev,sizea,
                x,xv,xa,y,yv,ya,dir,dirv,dira,vel,velv,vela,
                r,rv,ra,g,gv,ga,b,bv,ba,a,av,aa=sample(slot)
            return {
                trail=trail,life=life,size=size,sizev=sizev,sizea=sizea,
                x=x,xv=xv,xa=xa,y=y,yv=yv,ya=ya,
                dir=dir,dirv=dirv,dira=dira,vel=vel,velv=velv,vela=vela,
                r=r,rv=rv,ra=ra,g=g,gv=gv,ga=ga,b=b,bv=bv,ba=ba,a=a,av=av,aa=aa,
            }
        end,
    }
end
return M
