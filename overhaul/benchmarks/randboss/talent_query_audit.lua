-- Count/timestamp the existing pre-availability talent queries in both tactical AIs.
-- Uses only raw fields already consumed by the relevant getters; no extra
-- talent callbacks, cooldown methods or RNG calls are executed.
return function(log)
    local npc=require "mod.class.NPC"
    local base=require "engine.interface.ActorTalents"
    local clock=core.game.fixtureClock
    local results={}
    local observed={}
    local tactical_ai=npc.ai_def and npc.ai_def.use_tactical
    local canonical=true
    local names={"getTalentTarget","getTalentRequiresTarget","getTalentRange","getTalentRadius"}
    for _,key in ipairs(names) do
        canonical=canonical and npc[key]==base[key]
    end
    local function classify(a,t)
        if t.mode~="activated" and t.mode~="sustained" then return "nonusable_mode" end
        if t.no_npc_use then return "no_npc_use" end
        if t.cooldown and a.talents_cd and (a.talents_cd[t.id] or 0)>0 then return "cooldown_raw" end
        return "other"
    end
    local function static(t)
        -- For a potential early exit of the entire evaluation path, not merely
        -- an isolated getter. A target table is excluded: getter mutates it.
        return canonical and t.target==nil and not t.onAIGetTarget and
            type(t.ai_level)~="function" and type(t.tactical)=="table" and
            getmetatable(t.tactical)==nil and type(rawget(t.tactical,"self"))~="function" and type(t.requires_target)~="function" and
            type(t.range)~="function" and type(t.radius)~="function"
    end
    local fields={getTalentTarget="target",getTalentRequiresTarget="requires_target",getTalentRange="range",getTalentRadius="radius"}
    for _,key in ipairs(names) do
        local orig=npc[key]
        npc[key]=function(a,t,...)
            local caller=debug.getinfo(2,"Sf")
            local source=caller and caller.short_src or "?"
            observed[source]=(observed[source] or 0)+1
            if type(t)~="table" or not caller or not (caller.func==tactical_ai or source:find("tactical.lua",1,true)) then
                return orig(a,t,...)
            end
            local label=classify(a,t)
            local ai=source:find("improved_tactical",1,true) and "improved" or "old"
            local field=rawget(t,fields[key])
            -- Improved tactical uses range even for unavailable spells to update
            -- combat range/movement statistics. Static query != skippable talent.
            local kind=ai=="improved" and (type(field)=="function" and "dynamic_getter" or "static_getter") or (static(t) and "static_candidate" or "dynamic_or_table")
            local k=ai.."|"..key.."|"..label.."|"..kind
            local row=results[k]
            if not row then row={ai,key,label,kind,0,0};results[k]=row end
            local ts=clock()
            local v=orig(a,t,...)
            row[5]=row[5]+1
            row[6]=row[6]+clock()-ts
            return v
        end
    end
    return function()
        log("TALENT_QUERY_CANONICAL",tostring(canonical))
        for source,count in pairs(observed) do log("TALENT_QUERY_SOURCE",source,count) end
        for _,r in pairs(results) do log("TALENT_QUERY",r[1],r[2],r[3],r[4],r[5],("%.6f"):format(r[6])) end
    end
end
