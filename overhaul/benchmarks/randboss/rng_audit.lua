-- Optional diagnostic journal. No random draws are introduced.
-- Records Lua-visible gameplay RNG calls; native/previously captured aliases
-- are covered only by the per-tick RNG snapshot.
return function(initial, first, printrow)
    local journal, visual_depth, phase = 0, 0, "idle"
    local render_rng
    local function value(v)
        if type(v)=="number" then return ("%.17g"):format(v) end
        if type(v)=="boolean" or type(v)=="string" then return (tostring(v):gsub("[\t\r\n]"," ")) end
        return type(v)
    end
    local function args(...)
        local out={}
        for i=1,select("#",...) do out[i]=value(select(i,...)) end
        return table.concat(out,",")
    end
    local through=tonumber(__module_extra_info.randboss_fixture_rng_audit_through) or 0
    local function active()
        local step=game.turn-initial+1
        return step>=first and (through==0 or step<=through)
    end
    local function install(tbl,key,label)
        local orig=tbl[key]
        if type(orig)~="function" then return end
        tbl[key]=function(...)
            if visual_depth>0 or not active() then return orig(...) end
            local result=orig(...)
            local caller=debug.getinfo(2,"Sl")
            local site=caller and (caller.short_src..":"..caller.currentline) or "?"
            local owner=""
            -- nearest actor in the call stack, independent
            -- of transient UID allocation (fixed arena slots when available).
            for frame=2,22 do
                if not debug.getinfo(frame,"f") then break end
                local name, obj=debug.getlocal(frame,1)
                if type(obj)=="table" and (obj.arena_slot or obj.__is_actor or obj.__is_projectile) then
                    owner=table.concat({value(obj.arena_slot or obj.name),value(obj.x),value(obj.y)},":")
                    break
                end
            end
            journal=journal+1
            local a=args(...)
            local iter=game.level and game.level.last_iteration
            local entity=iter and iter.e
            local acting=entity and table.concat({value(entity.arena_slot or entity.name),value(entity.x),value(entity.y)},":") or ""
            printrow("RNG",game.turn-initial,phase,journal,label,site,acting,owner,a,value(result))
            if key=="seed" or key=="randomseed" then return end
            return result
        end
    end
    for _,k in ipairs{"__call","range","avg","dice","seed","chance","percent","normal","normalFloat","float"} do install(rng,k,k) end
    install(math,"random","math.random")
    install(math,"randomseed","math.randomseed")
    local old_remove=rng.tableRemove
    rng.tableRemove=function(list)
        if visual_depth>0 or not active() then return old_remove(list) end
        local site=debug.getinfo(2,"Sl")
        local source=site and site.short_src or ""
        if not (source:find("necrosis.lua",1,true) or source:find("dreadmaster.lua",1,true) or source:find("timeline-threading.lua",1,true) or source:find("augmented-striking.lua",1,true) or source:find("projection.lua",1,true) or source:find("air.lua",1,true)) then
            return old_remove(list)
        end
        local function who(a)
            if type(a)~="table" then return value(a) end
            if type(a[1])=="table" and a[1].__is_actor then a=a[1] end
            return table.concat({value(a.arena_slot or a.name),value(a.x),value(a.y)},":")
        end
        local order={}
        for i,a in ipairs(list) do order[i]=who(a) end
        local result=old_remove(list)
        printrow("LOTTERY",game.turn-initial,phase,journal, source..":"..site.currentline,table.concat(order,";"),who(result))
        return result
    end
    if core.particles.visualCall then
        local original=core.particles.visualCall
        local function leave(ok, ...)
            visual_depth=visual_depth-1
            if not ok then error((...),0) end
            return ...
        end
        core.particles.visualCall=function(...)
            visual_depth=visual_depth+1
            return leave(pcall(original,...))
        end
    end
    return function(p)
        if p=="display" then render_rng=rng.getState()
        elseif phase=="display" and render_rng then
            local post=rng.getState()
            printrow("DISPLAY_RNG",game.turn-initial,post==render_rng and "unchanged" or "CHANGED")
            render_rng=nil
        end
        phase=p
    end
end
