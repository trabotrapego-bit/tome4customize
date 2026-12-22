-- GPL-3.0-or-later. Isolated AI experiment, never installed into a normal save.
-- The 5/5 coefficients preserve the matched 1.7.6 damage ratios before
-- per-talent roll ranges and divisions. Scale Lightning's upper bound to 175.
local T = {version="archmage-gear-inc-v1"}
local upper = {
    T_LIGHTNING=175,
    T_MANATHRUST=113.08479941102998,
    T_CHAIN_LIGHTNING=166.8301423390384,
    T_SHOCK=139.95241479533766,
    T_ARCANE_VORTEX=169.80299898281828,
    T_NOVA=99.10400791301207,
    T_THUNDERSTORM=37.35361560295226,
    T_HURRICANE=73.12585436277024,
    T_ICE_SHARDS=97.42920565136824,
    T_FLAME=145.15431866084185,
}

function T.damage(a,t,level)
    local id = type(t)=="table" and t.id or t
    local v = upper[id]
    if not v or a~=game.player then return end
    return level>0 and v*(.2+.8*level/6.5) or 0
end

function T.item(o)
    if not o or o.subtype=="staff" then return 0 end
    return math.max(0,math.floor((o.wielder and o.wielder.combat_spellpower or 0)+.5))
end

function T.total(a)
    local n=0
    for _,bag in pairs(a.inven or {}) do
        if type(bag)=="table" and bag.worn then
            for _,o in ipairs(bag) do n=n+T.item(o) end
        end
    end
    return n
end

function T.inc(c)
    local t=c.talent
    if not c.source or type(t)~="table" or not (t.is_spell or upper[t.id]) or c.weapon or c.melee or c.ammo
            or c.reflected or c.snapshot or (c.source~=game.player and c.source~=T.probe) then return 0 end
    return T.total(c.source)
end

function T.verify(a)
    if T.checked or not a or a~=game.player or not a.inven or not a.T_LIGHTNING then return end
    local D = require "mod.class.combat.DamageCalculator"
    local function check(x,n) assert(math.abs(x-n)<1e-6, tostring(x).." != "..tostring(n)) end
    check(T.damage(a,"T_LIGHTNING",6.5),175)
    check(T.damage(a,"T_LIGHTNING",7.8),203)
    check(T.damage(a,"T_LIGHTNING",2.6),91)
    assert(not T.damage({},"T_LIGHTNING",6.5))
    assert(not T.damage(a,"T_FEATHER_WIND",6.5))
    local ring={subtype="ring",wielder={combat_spellpower=12}}
    local staff={subtype="staff",wielder={combat_spellpower=27}}
    local fake={inven={{worn=true,ring,staff},{worn=false,ring}},inc_damage={LIGHTNING=20},
        staff_attunement_more={LIGHTNING=15}, combat_spellpower=39}
    T.probe=fake
    local ctx={source=fake,base={LIGHTNING=100},talent={is_spell=true,id="T_LIGHTNING"}}
    local function hit(n) check(D.offence(ctx).LIGHTNING,n) end
    hit(100*1.32*1.15)
    ctx.snapshot=true hit(100) ctx.snapshot=false
    ctx.weapon={} hit(100*1.20*1.15) ctx.weapon=nil
    fake.combat_spellpower=999 hit(100*1.32*1.15)
    ctx.talent={} hit(100*1.20*1.15)
    assert(ring.wielder.combat_spellpower==12 and staff.wielder.combat_spellpower==27)
    T.probe=nil
    T.checked=true
    print("[ARCHMAGE-TRIAL] PASS",T.version)
end
return T
