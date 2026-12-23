-- Opt-in, narrow determinism diagnostics; no RNG draws or gameplay changes.
-- Do not use instrumented runs for performance comparisons.
return function(initial, first, log)
    local md5=require "md5"
    local A=require "mod.class.combat.AilmentSystem"
    local H=require "mod.class.combat.HitCalculator"
    local S=require "mod.class.combat.CombatScaling"
    local DamageType=require "engine.DamageType"
    local Map=require "engine.Map"
    local function wanted(a)
        return type(a)=="table" and (a.name=="Gotzkkan the dwarf" or a.name=="Amahdurasp the shalore")
    end
    local function id(a)
        if type(a)~="table" then return "" end
        return table.concat({tostring(a.arena_slot or a.name or a.__CLASSNAME or ""),tostring(a.x or ""),tostring(a.y or "")},":")
    end
    local function scalar(v)
        local t=type(v)
        if t=="number" then return ("%.17g"):format(v) end
        if t=="boolean" or t=="string" then return (tostring(v):gsub("[\t\r\n]"," ")) end
        return ""
    end
    local function records(t,depth)
        if type(t)~="table" then return scalar(t) end
        if t.__is_actor then return id(t) end
        if depth<=0 or t.__CLASSNAME then return "" end
        local r={}
        for k,v in pairs(t) do
            if (type(k)=="string" or type(k)=="number") and
                (type(v)=="number" or type(v)=="boolean" or type(v)=="string" or type(v)=="table") then
                -- Exclude obvious cosmetic runtime data and transient IDs.
                local ks=tostring(k)
                if ks~="uid" and ks~="particle" and ks~="particles" and ks~="image" and
                   not ks:find("^shader") and not ks:find("^_") then
                    local val=records(v,depth-1)
                    if val~="" then r[#r+1]=ks.."="..val end
                end
            end
        end
        table.sort(r)
        return "{"..table.concat(r,";").."}"
    end
    local function state(a)
        local control=records(a.oh_control,3)
        local eff=records(a.tmp,3)
        local res={}
        for _,r in ipairs(a.resources_def or {}) do
            local name=r.short_name
            if name and type(a[name])=="number" then res[#res+1]=name.."="..scalar(a[name]) end
        end
        table.sort(res)
        local core=table.concat({scalar(a.life),scalar(a.max_life),scalar(a.dead),scalar(a.oh_entropy),
            scalar(a.oh_entropy_turn),scalar(a.oh_hard),scalar(a.oh_protect),records(a.energy,2),
            records(a.talents_cd,1),table.concat(res,","),scalar(a.silence_immune),scalar(a.silenced),
            scalar(a.combat_mentalresist),scalar(a.combat_spellpower)},":")
        return control,eff,core
    end
    local function focus(kind,a,extra)
        if not wanted(a) then return end
        local c,e,r=state(a)
        log("FOCUS_STATE",game.turn-initial,kind,id(a),extra or "",md5.sumhexa(rng.getState()),c,e,r)
    end
    local function active() return game.turn-initial+1>=first end
    local hit=H.roll
    H.roll=function(src,dst,c)
        if not (active() and wanted(dst)) then return hit(src,dst,c) end
        local before=tostring(dst.oh_entropy)..":"..tostring(dst.oh_entropy_turn)
        local ok,chance=hit(src,dst,c)
        log("FOCUS_HIT",game.turn-initial,id(src),id(dst),before,tostring(dst.oh_entropy)..":"..tostring(dst.oh_entropy_turn),tostring(ok),tostring(chance))
        return ok,chance
    end
    local effect=A.onEffect
    A.onEffect=function(a,e,p)
        if not (active() and wanted(a)) then return effect(a,e,p) end
        local label=e.name..":"..id(p.src or p.oh_source)
        focus("effect_pre",a,label)
        local result=effect(a,e,p)
        focus("effect_post",a,label..":blocked="..tostring(result))
        return result
    end
    local trace=S.trace
    S.trace=function(kind,...)
        if active() then
            if kind=="ailment" then
                local src,dst=...
                if wanted(__uids[dst]) then
                    local fields={}
                    for i=3,select("#",...) do fields[#fields+1]=scalar(select(i,...)) end
                    log("FOCUS_AILMENT",game.turn-initial,id(__uids[src]),id(__uids[dst]),table.concat(fields,"|"))
                end
            end
        end
        return trace(kind,...)
    end
    local sanctity=DamageType:get(DamageType.SANCTITY)
    local project=sanctity.projector
    sanctity.projector=function(src,x,y,typ,dam,p)
        local actor=game.level.map(x,y,Map.ACTOR)
        local watched=active() and actor and (wanted(actor) or wanted(src))
        if watched then focus("sanctity_pre",actor,id(src)..":"..scalar(dam)) end
        local v,w=project(src,x,y,typ,dam,p)
        if watched then focus("sanctity_post",actor,id(src)) end
        return v,w
    end
    return function(step)
        if step<first-1 then return end
        local arows,erows,rrows,mrows={},{},{},{}
        for _,a in ipairs(game.level.e_array) do
            if a.__is_actor then
                local aid=id(a)
                local c,e,r=state(a)
                arows[#arows+1]=aid.."="..c
                erows[#erows+1]=aid.."="..e
                rrows[#rrows+1]=aid.."="..r
                focus("tick_end",a)
            end
        end
        for i,e in ipairs(game.level.map.effects or {}) do
            local coords={}
            local order={}
            for x,ys in pairs(e.grids or {}) do
                for y,_ in pairs(ys) do
                    local cell=tostring(x)..":"..tostring(y)
                    coords[#coords+1]=cell
                    order[#order+1]=cell
                end
            end
            table.sort(coords)
            mrows[#mrows+1]=table.concat({i,id(e.src),scalar(e.damtype),scalar(e.duration),scalar(e.x),scalar(e.y),
                scalar(e.radius),records(e.dam,2),table.concat(coords,","),table.concat(order,",")},":")
        end
        table.sort(arows);table.sort(erows);table.sort(rrows)
        log("STATE_EXTRA",step,md5.sumhexa(table.concat(arows,"\n")),md5.sumhexa(table.concat(erows,"\n")),
            md5.sumhexa(table.concat(rrows,"\n")),md5.sumhexa(table.concat(mrows,"\n")))
    end
end
