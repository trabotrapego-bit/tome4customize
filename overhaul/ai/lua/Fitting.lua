-- Read-only equipment projection. No onWear/onTakeoff, energy, RNG or live
-- temporary values. Only the player and identified, wearable items are read.
local F={}
local function shallow(src)
    local out={}
    for k,v in pairs(src or {}) do out[k]=v end
    return out
end
local function noop() end

-- Entity's temporary-value methods also write __t* bookkeeping beside a
-- property. Copy both the touched paths and these maps before either pass.
local function isolate(dst,src,k,value,depth)
    depth=depth or 1
    assert(depth<=6,"unsupported nested modifier")
    for _,prefix in ipairs{"__thighest_","__tlowest_","__tlast_"} do
        local name=prefix..k
        if src[name] and dst[name]==src[name] then dst[name]=shallow(src[name]) end
    end
    if type(value)=="table" and type(src[k])=="table" then
        if dst[k]==src[k] then dst[k]=shallow(src[k]) end
        for child,v in pairs(value) do isolate(dst[k],src[k],child,v,depth+1) end
    end
end

local function shadow(p)
    local q=setmetatable(shallow(p),getmetatable(p))
    q.inven=shallow(p.inven)
    q.compute_vals=shallow(p.compute_vals)
    q.compute_vals.n=q.compute_vals.n or 0
    q.stats=shallow(p.stats)
    q.inc_stats=shallow(p.inc_stats)
    q.turn_procs=shallow(p.turn_procs)
    q.checkEncumbrance=noop
    q.fireTalentCheck=noop
    q.checkOnDefenseCall=noop
    q.onTemporaryValueChange=function(self,prop,v,base)
        if base==self.inc_stats then self:onStatChange(prop,v)
        elseif prop=="global_speed_add" then self:recomputeGlobalSpeed() end
    end
    return q
end

local methods={
    armor="combatArmor",hardiness="combatArmorHardiness",defense="combatDefense",
    rangedDefense="combatDefenseRanged",fatigue="combatFatigue",physicalPower="combatPhysicalpower",
    spellPower="combatSpellpower",mindPower="combatMindpower",spellCrit="combatSpellCrit",
    mindCrit="combatMindCrit",physicalSave="combatPhysicalResist",spellSave="combatSpellResist",
    mentalSave="combatMentalResist",spellSpeed="combatSpellSpeed",mindSpeed="combatMindSpeed",
    accuracy="combatAttack",maxLoad="getMaxEncumbrance",
    moveCost="combatMovementSpeed",seeStealth="combatSeeStealth",seeInvisible="combatSeeInvisible",
}
local function stats(q)
    local t={}
    for _,k in ipairs{"str","dex","con","mag","wil","cun","lck"} do t[k]=q:getStat(k) end
    for _,k in ipairs{"max_life","life_regen","healing_factor","die_at","global_speed",
                      "movement_speed","ignore_direct_crits","crit_power","max_encumber"} do
        t[k]=q[k] or 0
    end
    for _,r in ipairs(q.resources_def) do
        if not r.talent or q.talents[r.talent] then
            if r.maxname then t[r.maxname]=q[r.maxname] end
            if r.regen_prop then t[r.regen_prop]=q[r.regen_prop] end
        end
    end
    for k,m in pairs(methods) do t[k]=q[m](q) end
    t.critMultiplier=150+(q.combat_critical_power or 0)
    local main=(q:getInven("MAINHAND") or {})[1]
    local quiver=(q:getInven("QUIVER") or {})[1]
    local weapon=main and main.combat
    local ranged=main and main.archery_kind
    local ammo=ranged and quiver and quiver.archery_ammo==main.archery and quiver.combat or nil
    t.launcherReady=ammo and 1 or 0
    if ranged and not ammo then
        -- A sling pouch can physically fit the quiver slot while holding a
        -- bow, but its stats can never be combined with the bow's damage.
        t.weaponDamage,t.weaponAccuracy,t.weaponAPR,t.weaponCrit=0,0,0,0
    elseif weapon or q.combat then
        t.weaponDamage=q:combatDamage(weapon,nil,ammo)
        t.weaponAccuracy=ammo and q:combatAttackRanged(weapon,ammo) or q:combatAttack(weapon)
        t.weaponSpeed=q:combatSpeed(weapon)
        t.weaponAPR=q:combatAPR(ammo or weapon)+(ammo and weapon and weapon.apr or 0)
        t.weaponCrit=q:combatCrit(ammo or weapon)
    end
    local off=(q:getInven("OFFHAND") or {})[1]
    if off and off.combat then
        t.offhandAccuracy=q:combatAttack(off.combat)
        t.offhandAPR=q:combatAPR(off.combat)
        t.offhandCrit=q:combatCrit(off.combat)
        t.offhandSpeed=q:combatSpeed(off.combat)
        t.offhandDamage=q:combatDamage(off.combat)*q:getOffHandMult(off.combat)
    end
    for _,k in ipairs{"PHYSICAL","FIRE","COLD","LIGHTNING","ACID","NATURE","BLIGHT","LIGHT",
                      "DARKNESS","ARCANE","MIND","TEMPORAL"} do
        t["resist."..k]=q:combatGetResist(k)
        t["cap."..k]=(q.resists_cap.all or 0)+(q.resists_cap[k] or 0)
        t["penetration."..k]=q:combatGetResistPen(k)
        t["affinity."..k]=q:combatGetAffinity(k)
        t["flat."..k]=q:combatGetFlatResist(k)
        t["increase."..k]=q:combatGetDamageIncrease(k)
    end
    return t
end

local function changed(out,key,x,y)
    if x==y then return end
    if type(x)=="number" or type(y)=="number" then
        x,y=x or 0,y or 0
        if type(x)=="number" and type(y)=="number" and math.abs(x-y)<1e-7 then return end
    end
    local function simple(v) return type(v)=="number" or type(v)=="string" or type(v)=="boolean" or v==nil end
    if simple(x) and simple(y) and (x or false)~=(y or false) then out[key]={x or false,y or false} end
end

-- Include nested numeric modifiers such as resists_pen, talents, damage
-- affinities and status immunities even when absent from the fixed sheet.
-- Combat descriptors can point back to the object, inventory and world.
-- Only descend into documented, scalar maps of identified equipment.
local maps={resists=true,resists_cap=true,resists_pen=true,inc_damage=true,damage_affinity=true,
    talents_types_mastery=true,learn_talent=true,talents_bonus=true,talents_inc_damage=true,
    talent_cd_reduction=true,inc_resource_multi=true,damage_on_melee_hit=true,melee_project=true,
    ranged_project=true,can_breath=true,dammod=true,burst_on_hit=true,burst_on_crit=true,
    flat_damage_armor=true,combat_dam_vs=true,combat_atk_vs=true,inc_damage_actor_type=true}
local function leaves(out,prefix,before,after,keys,depth)
    for k,v in pairs(keys or {}) do
        if type(k)=="number" or type(k)=="string" then
            local name=prefix..k
            local x,y=before and before[k],after and after[k]
            if depth==1 and maps[k] and type(v)=="table" then
                leaves(out,name..".",type(x)=="table" and x or nil,type(y)=="table" and y or nil,v,depth+1)
            elseif type(v)=="number" or type(v)=="boolean" then changed(out,name,x,y) end
        end
    end
end

local function project(p,base,item,index)
    local slot=p.inven_def[item.slot].id
    local previous=p.inven[slot][index]
    assert(not previous or previous:isIdentified(),"unidentified worn item")
    local q=shadow(p)
    local notices={}
    for _,o in pairs({previous,item}) do
        for k,v in pairs(o.wielder or {}) do isolate(q,p,k,v) end
        if o.set_list or o.set_complete then notices.set=true end
        if o.on_wear or o.on_takeoff or o.tinker or o.tinkered or o.cursed or o.subtype=="mindstar"
           or o.power_source and o.power_source.antimagic then notices.script=true end
        if o.wielder and o.wielder.learn_talent or o.talents_add_levels_filters then notices.talents=true end
        if o.talent_on_spell or o.talent_on_mind or o.talent_on_wild_gift or o.use_power or o.use_talent then notices.proc=true end
    end
    if previous then
        -- A staff's configured element can change its current description.
        -- Remove exactly the installed handles, as ActorInventory does.
        for k,entry in pairs(previous.wielded or {}) do
            local prop,id=k,entry
            if type(entry)=="table" then prop,id=entry[1],entry[2] end
            local value=q.compute_vals[id]
            assert(value~=nil,"missing worn modifier")
            if type(prop)=="table" then
                local path=value
                for i=#prop,1,-1 do path={[prop[i]]=path} end
                isolate(q,p,prop[1],path[prop[1]])
            else isolate(q,p,prop,value) end
            q:removeTemporaryValue(prop,id)
        end
    end
    q.inven[slot]=shallow(p.inven[slot])
    q.inven[slot][index]=item
    for k,v in pairs(item.wielder or {}) do q:addTemporaryValue(k,v) end
    local result=stats(q)
    local main=(q:getInven("MAINHAND") or {})[1]
    if main and main.archery_kind and result.launcherReady==0 then notices.ammunition=true end
    local out={}
    for k,v in pairs(result) do changed(out,k,base[k],v) end
    for k,v in pairs(base) do if result[k]==nil then changed(out,k,v,nil) end end
    for _,o in pairs({previous,item}) do
        leaves(out,"mod.",p,q,o.wielder,1)
        leaves(out,"item.",previous and previous.combat,item.combat,o.combat,1)
    end
    return {changes=out,conditional=notices,maxLoad=result.maxLoad}
end

-- The party owns the item until the transfer dialog actually succeeds.
-- Project its modifiers on the same isolated actor as ordinary fittings.
function F.emptySlot(p,item)
    local ok,res=pcall(function() return project(p,stats(shadow(p)),item,1) end)
    if ok and not next(res.conditional) then return res end
end

function F.compare(p,player,which)
    local out={}
    local ok,base=pcall(stats,shadow(p))
    for _,r in ipairs(player.gear) do
        if r.known and r.wearable and r.capacity>0 and (which==true or which==r.ref) then
            local item=p.inven[r.inven][r.index]
            -- wearObject fills a free position even with force_item. Only
            -- a full inventory can actually displace a chosen object.
            local count=#p:getInven(r.slot)
            local free=count<r.capacity and count+1
            for index=free or 1,free or r.capacity do
                local key=tostring(r.ref)..(r.capacity>1 and ":"..index or "")
                local success,res=pcall(project,p,base,item,index)
                if ok and success then out[key]=res
                else out[key]={unavailable=true,at=tostring(ok and res or base):match("([%w_]+%.lua:%d+)")} end
            end
        end
    end
    return out,ok and base or nil
end
return F
