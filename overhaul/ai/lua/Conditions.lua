-- Evaluate only player resources, visible actors and decisions from this fight.
local DamageType=require "engine.DamageType"
local T=require "mod.class.ai.Trace"
local View=require "mod.class.ai.View"
local M={}
local function inside(x,span,max)
    if type(x)~="number" or span.min and x<span.min or span.max and x>span.max then return false end
    if span.minPct or span.maxPct then
        if not max or max<=0 or max==math.huge then return false end
        if span.minPct and x/max<span.minPct or span.maxPct and x/max>span.maxPct then return false end
    end
    return true
end
local function resource(p,name)
    if name=="ammo" then
        local q=p.inven[p.INVEN_QUIVER]
        local a=q and q[1] and q[1].combat
        if a then return a.shots_left,a.capacity end
    elseif name=="gems" then
        local stack=p:hasAlchemistWeapon()
        if stack then return stack:getNumber() end
    elseif name=="life" then return p.life,p.max_life
    else
        local r=p.resources_def[name]
        if r and (not r.talent or p.talents[r.talent]) then
            return p[name],p[r.maxname]
        end
    end
end

-- Inactive pools still have backing numbers (an Alchemist can have zero
-- stamina without knowing Stamina Pool). These must not trigger a rest.
local function low(p,k,limit)
    local val,cap=resource(p,k)
    return val and cap and cap>0 and val<cap*limit
end

function M.shouldRest(p,plan)
    local thresholds=plan and plan.rest
    if p.life<p.max_life then
        if not thresholds or p.life<p.max_life*(thresholds.life or 1)
           or (p.life_regen or 0)<=0 or p:attr("no_life_regen") then return true end
        -- Only let minor, naturally regenerating injuries heal while exploring.
        for id in pairs(p.tmp) do
            local def=p.tempeffect_def[id]
            if def and def.status=="detrimental" then return true end
        end
    end
    return low(p,"stamina",thresholds and thresholds.stamina or .8)
        or low(p,"mana",thresholds and thresholds.mana or .65)
end
local function turns(a,effects)
    for id,span in pairs(effects) do
        local eff=a:hasEffect(id)
        if not eff or not inside(eff.dur,span) then return false end
    end
    return true
end

-- The percentage is shown in the visible Damage Shield effect's long_desc.
-- Other passive reflection sources are deliberately not inferred.
function M.reflect(a)
    if a and (a.damage_shield_absorb or 0)>0 and (a.damage_shield_reflect or 0)>0
        and a:hasEffect("EFF_DAMAGE_SHIELD") then return a.damage_shield_reflect end
    return 0
end

function M.matches(w,z,a,dist,cluster)
    if not w then return true end
    local p,f=z.p,z.fight
    if w.hpBelow and z.hp>=w.hpBelow or w.hpAbove and z.hp<=w.hpAbove then return false end
    if w.rawHpBelow or w.rawHpAbove then
        local life=p.life/math.max(1,p.max_life)
        if w.rawHpBelow and life>=w.rawHpBelow or w.rawHpAbove and life<=w.rawHpAbove then return false end
    end
    if w.foes and #z.enemies<w.foes or w.maxFoes and #z.enemies>w.maxFoes then return false end
    -- Count neighbours of the actor regardless of the targeted enemy or
    -- ability shape. The candidate loop reuses these counts for one decision.
    if w.minAdjacentFoes then
        if #z.enemies<w.minAdjacentFoes then return false end
        if not z.adjacentFoes then
            z.adjacentFoes=0
            for _,e in ipairs(z.enemies) do
                if math.max(math.abs(e.actor.x-p.x),math.abs(e.actor.y-p.y))==1 then
                    z.adjacentFoes=z.adjacentFoes+1
                end
            end
        end
        if z.adjacentFoes<w.minAdjacentFoes then return false end
    end
    if w.maxAdjacentAllies then
        if not z.adjacentAllies then
            z.adjacentAllies=0
            for _,a in ipairs(View.visible(p)) do
                if not a.hostile and math.max(math.abs(a.x-p.x),math.abs(a.y-p.y))==1 then
                    z.adjacentAllies=z.adjacentAllies+1
                end
            end
        end
        if z.adjacentAllies>w.maxAdjacentAllies then return false end
    end
    if w.minEnemyDistance then
        for _,e in ipairs(z.enemies) do
            if core.fov.distance(p.x,p.y,e.actor.x,e.actor.y)<w.minEnemyDistance then return false end
        end
    end
    if w.minSummons or w.maxSummons then
        if not z.summons then
            z.summons=0
            for _,a in ipairs(View.visible(p)) do
                if a.summoned and not a.hostile then z.summons=z.summons+1 end
            end
        end
        if w.minSummons and z.summons<w.minSummons or w.maxSummons and z.summons>w.maxSummons then return false end
    end
    if w.boss~=nil and w.boss~=z.boss then return false end
    if w.lineBlocked~=nil and w.lineBlocked~=(z.intercept==true) then return false end
    if w.minStep and z.step<w.minStep or w.maxStep and z.step>w.maxStep then return false end
    if w.stamina and (resource(p,"stamina") or 0)<w.stamina or w.ammo and (z.ammo or 0)<w.ammo then return false end
    if w.noShield~=nil and ((p.damage_shield_absorb or 0)<=0)~=w.noShield then return false end
    if w.shieldBelow and (p.damage_shield_absorb or 0)>=w.shieldBelow then return false end
    if w.effect and not p:hasEffect(w.effect) or w.without and p:hasEffect(w.without) then return false end
    if w.effectTurns and not turns(p,w.effectTurns) then return false end
    if w.known and not p:knowTalent(w.known) then return false end
    if w.active and not p:isTalentActive(w.active) then return false end
    if w.ready and (not p:knowTalent(w.ready) or p:isTalentCoolingDown(w.ready)) then return false end
    if w.weapon then
        local bag=p.inven[p.INVEN_MAINHAND]
        if not bag or not bag[1] or bag[1].subtype~=w.weapon then return false end
    end
    if w.resource then
        for name,span in pairs(w.resource) do
            local val,max=resource(p,name)
            if not inside(val,span,max) then return false end
        end
    end
    if w.cooldown then
        for id,span in pairs(w.cooldown) do
            if not p:knowTalent(id) or not inside(p.talents_cd[id] or 0,span) then return false end
        end
    end
    if w.last and f.last~=w.last and f.alias~=w.last then return false end
    if w.used then
        local at=f.used[w.used.skill]
        if not at or T.actions-at>w.used.within then return false end
    end
    if w.recentLoss then
        local sum=0
        for i=0,w.recentLoss.within-1 do sum=sum+(f.loss[(T.actions-i)%64] or 0) end
        if sum<w.recentLoss.min then return false end
    end
    if w.cluster and cluster<w.cluster then return false end
    if w.minReflect or w.maxReflect then
        if not a then return false end
        local pct=M.reflect(a)
        if w.minReflect and pct<w.minReflect or w.maxReflect and pct>w.maxReflect then return false end
    end
    if w.name or w.unitType or w.subtype or w.minRange or w.maxRange or w.minRank or w.maxRank
       or w.targetEffect or w.targetWithout or w.targetTurns or w.marked~=nil or w.foeAbove or w.foeBelow
       or w.foeShieldBelow or w.resist then
        if not a then return false end
        if w.name and a:getName()~=w.name or w.unitType and a.type~=w.unitType or w.subtype and a.subtype~=w.subtype then return false end
        if w.minRange and dist<w.minRange or w.maxRange and dist>w.maxRange then return false end
        if w.minRank and (a.rank or 1)<w.minRank or w.maxRank and (a.rank or 1)>w.maxRank then return false end
        if w.targetEffect and not a:hasEffect(w.targetEffect) or w.targetWithout and a:hasEffect(w.targetWithout) then return false end
        if w.targetTurns and not turns(a,w.targetTurns) then return false end
        if w.marked~=nil then
            local mark=a:hasEffect(a.EFF_MARKED) or p:isTalentActive(p.T_CONCEALMENT)
            if (not not mark)~=w.marked then return false end
        end
        if w.foeShieldBelow and (a.damage_shield_absorb or 0)>=w.foeShieldBelow then return false end
        local life=a.life/math.max(1,a.max_life)
        if w.foeAbove and life<=w.foeAbove or w.foeBelow and life>=w.foeBelow then return false end
        if w.resist then
            for school,span in pairs(w.resist) do
                local id=DamageType[school]
                if not id or not inside(a:combatGetResist(id),span) then return false end
            end
        end
    end
    if w.all then
        for _,part in ipairs(w.all) do if not M.matches(part,z,a,dist,cluster) then return false end end
    end
    if w["not"] and M.matches(w["not"],z,a,dist,cluster) then return false end
    if w.any then
        for _,part in ipairs(w.any) do if M.matches(part,z,a,dist,cluster) then return true end end
        return false
    end
    return true
end
return M
