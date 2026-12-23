-- Disposable normal-save fixture. GPL-3.0-or-later.
local _,arena=assert(loadfile("/bootstrap/arena.lua"))()
local Faction=require "engine.Faction"
local Map=require "engine.Map"
local md5=require "md5"
local fixture_print=print
local function log(...) fixture_print("@@FIXTURE",...) end
local function scalar(v)
    local t=type(v)
    if t=="number" then return ("%.17g"):format(v) end
    if t=="boolean" or t=="string" then return tostring(v) end
    return ""
end
-- Canonical small tables (no entity identities, pointer addresses or function
-- bytecode); the host separately checks the byte-identical save archive.
local function record(v,depth)
    if type(v)~="table" or depth<=0 then return scalar(v) end
    local out={}
    for k,x in pairs(v) do
        if type(k)=="string" or type(k)=="number" then
            local t=type(x)
            if t=="string" or t=="number" or t=="boolean" or (t=="table" and depth>1 and not x.__CLASSNAME) then
                out[#out+1]=type(k)..":"..tostring(k).."="..record(x,depth-1)
            end
        end
    end
    table.sort(out)
    return "{"..table.concat(out,";").."}"
end
local function roster(n)
    local r={}
    for _,a in ipairs(game.level.e_array) do
        if a.arena_slot then assert(not r[a.arena_slot],"duplicate slot"); r[a.arena_slot]=a end
    end
    for i=1,n do
        local a=assert(r[i],"missing boss "..i)
        assert(a.level==50 and a.randboss and a.faction=="arena-"..i and not a.dead,"invalid boss "..i)
        assert(game.level:hasEntity(a) and game.level.map(a.x,a.y,Map.ACTOR)==a,"bad map actor "..i)
    end
    return r
end
local function actorLine(a,full)
    local out={tostring(a.arena_slot or ""),scalar(a.name),scalar(a.subtype),
        scalar(a.x),scalar(a.y),scalar(a.life),scalar(a.max_life),scalar(a.level),
        scalar(a.dead),scalar(a.faction),scalar(a.ai),scalar(a.energyBase),record(a.energy,1),
        record(a.talents_cd,1),record(a.sustain_talents,1)}
    if full then
        out[#out+1]=record(a.descriptor,3)
        out[#out+1]=record(a.talents,1)
        out[#out+1]=record(a.stats,1)
        for k,inv in pairs(a.inven or {}) do
            if type(k)=="number" and type(inv)=="table" then
                local items={}
                for i,o in ipairs(inv) do
                    items[#items+1]=table.concat({i,scalar(o.name),scalar(o.define_as),
                        scalar(o.material_level),scalar(o.type),scalar(o.subtype),
                        record(o.combat,3),record(o.wielder,3)},":")
                end
                out[#out+1]="inv"..k.."="..table.concat(items,"|")
            end
        end
        -- Inventory ids are keyed in a Lua hash table, so sort the records.
        table.sort(out)
    end
    return table.concat(out,"\t")
end
local function state(r,full)
    local lines,order={},{}
    local alive,actors,projectiles=0,0,0
    for i,a in ipairs(r) do
        lines[#lines+1]=i.."|"..actorLine(a,full)
        if not a.dead and game.level:hasEntity(a) then alive=alive+1 end
    end
    for _,a in ipairs(game.level.e_array) do
        if a.__is_actor then actors=actors+1
        elseif a.__CLASSNAME=="mod.class.Projectile" then projectiles=projectiles+1 end
        if a.arena_slot then order[#order+1]=a.arena_slot
        elseif a.__is_actor then order[#order+1]=actorLine(a,false) end
    end
    local digest=md5.sumhexa(table.concat(lines,"\n").."\nORDER:"..table.concat(order,"|"))
    return digest,alive,actors,projectiles,#game.level.map.effects
end
local function save(n,seed)
    assert(game.save_name=="ArenaObserver","fixture must use the isolated observer")
    game.paused=true
    -- Schedule after the birth screen's initial automatic save and UI loading.
    game:onTickEnd(function()
        local r=arena.populate(n,seed,true)
        game.paused=true
        assert(game.player:enoughEnergy(),"observer would auto-unpause")
        local digest,alive=state(r,true)
        assert(alive==n)
        local snapshot=rng.getState()
        local f={version=1,n=n,seed=seed,turn=game.turn,rng=snapshot,pre_digest=digest}
        game.level.arena_fixture=f
        log("SAVED_STATE",n,f.turn,digest,md5.sumhexa(snapshot))
        game:saveGame()
        savefile_pipe:forceWait()
        assert(game.turn==f.turn,"simulation advanced during fixture save")
        log("SAVE_DONE",n,f.turn)
        core.game.exit_engine()
    end)
end
local function resume(ticks)
    assert(game.save_name=="ArenaObserver","fixture must use the isolated observer")
    local f=assert(game.level.arena_fixture,"fixture metadata missing")
    assert(f.version==1 and game.turn==f.turn,"fixture turn mismatch")
    game.paused=true
    assert(game.player:enoughEnergy(),"observer would auto-unpause")
    arena.registerFactions(f.n)
    local r=roster(f.n)
    local pairs_checked=0
    for _,a in ipairs(r) do for _,b in ipairs(r) do
        if a~=b then assert(a:reactionToward(b)<0,"lost hostile faction"); pairs_checked=pairs_checked+1 end
    end end
    arena.installSpectator(game,game.player)
    local full_view=__module_extra_info.randboss_fixture_fullview
    if arena.arenaView then log("VIEW_BEFORE",arena.arenaView(game)) end
    if full_view then
        arena.lockArenaView(game)
        local seen, inside=arena.arenaView(game)
        assert(seen==540 and inside==540,"full arena visibility or viewport not restored")
    end
    if arena.arenaView then log("VIEW_READY",arena.arenaView(game)) end
    if __module_extra_info.randboss_fixture_logic_checks then
        local checks=assert(loadfile("/bootstrap/logic_checks.lua"))()
        checks.geometry(log)
        checks.reaction(log,r)
        checks.checker(log)
    elseif __module_extra_info.randboss_fixture_checker_check then
        assert(loadfile("/bootstrap/logic_checks.lua"))().checker(log)
    end
    if __module_extra_info.randboss_fixture_legacy_logic then
        local Actor=require "mod.class.Actor"
        Actor.__fast_saturated_reaction=false
        Map.__fast_entity_checkers=false
    end
    if __module_extra_info.randboss_fixture_projection_checks then
        assert(loadfile("/bootstrap/projection_checks.lua"))()(log,r)
    end
    if __module_extra_info.randboss_fixture_legacy_projection then
        require("engine.Target").__fast_resolved_targets=false
        require("engine.interface.ActorProject").__fast_project_grid_collection=false
        require("mod.class.interface.ActorAI").__fast_empty_tactic_targets=false
        Map.checkEntity=Map.__legacy_projection_checkEntity
        require("mod.class.Grid").__fast_actorless_block=false
    end
    local pre_digest=f.pre_digest
    local digest,alive,actors,projectiles,effects=state(r,true)
    assert(alive==f.n and pairs_checked==f.n*(f.n-1))
    -- Explicitly restore the exact SFMT state AFTER deserialization and UI
    -- initialization. Stock game RNG is seeded from wall-clock at startup.
    local locked=core.particles.fixtureCall or function(fn) return fn() end
    local function captureRestore()
        rng.setState(f.rng)
        assert(rng.getState()==f.rng,"RNG restore mismatch")
        return md5.sumhexa(rng.getState())
    end
    if __module_extra_info.randboss_fixture_presentation_checks then
        local start_rng=rng.getState()
        local calls=0
        local old_sound=game.playSound
        game.playSound=function(self,name) calls=calls+1;return nil end
        for i=1,20 do
            local synthetic={{chance=1,files={"a","b"},random_pos={rad=10}}}
            game.state:playAmbientSounds(game.level,synthetic,i)
            rng.visualRange(0,2)
            rng.visualFloat(-3,-2)
        end
        game.playSound=old_sound
        assert(calls==20, "ambient preflight did not execute sound branch")
        assert(rng.getState()==start_rng,"presentation consumed gameplay RNG")
        local a,b={},{}
        for i=1,400 do a[r[i]]=true end
        for i=400,1,-1 do b[r[i]]=true end
        local x,y=table.actorGridKeys(a),table.actorGridKeys(b)
        assert(#x==400 and #y==400)
        for i=1,#x do assert(x[i]==y[i],"actor-keyed ordering differs") end
        log("PRESENTATION_CHECKS",calls,#x,"gameplay_rng_unchanged","stable_actor_order")
    end
    if __module_extra_info.randboss_fixture_render_checks then
        if core.display.groundEffectClipEnabled then
            assert(loadfile("/bootstrap/ground_effect_checks.lua"))()(log)
        else error("ground render check unavailable") end
        if core.particles.fixtureInstancePixelCheck then
            local result={core.particles.fixtureInstancePixelCheck()}
            log("PARTICLE_INSTANCE_PIXEL_CHECK",unpack(result))
            assert((result[1]==true or result[1]==1) and result[2]==true and result[3]>=8 and result[7]<=1 and result[9]==0,"particle pixel comparison failed")
        else error("particle instance check unavailable") end
    end
    if core.display.groundEffectStats then core.display.groundEffectStats(true) end
    if core.particles.fixtureInstanceStats then core.particles.fixtureInstanceStats(true) end
    local rng_hash=locked(captureRestore)
    math.randomseed(f.seed)
    log("READY",f.n,f.turn,pre_digest,digest,rng_hash,pairs_checked,config.settings.particles_density)
    log("TRACE",0,digest,rng_hash,alive,actors,projectiles,effects)
    local initial=f.turn
    local original=game.tick
    local original_display=game.display
    local trace_at={[1]=true,[10]=true,[20]=true,[30]=true,[60]=true,[90]=true,[120]=true}
    local clock=assert(core.game.fixtureClock, "benchmark high-resolution clock missing")
    local last,depth=0,0
    local logic_ms,display_ms,frames,diagnostic_ms=0,0,0,0
    local step_rows={}
    local frame_rows={}
    local visual_rows={}
    local view_rows={}
    local visual_check=__module_extra_info.randboss_fixture_visual and core.particles.fixtureVisual
    if visual_check then core.particles.fixtureVisual(true) end
    local render_profile=__module_extra_info.randboss_fixture_render_profile
    local diagnostics=__module_extra_info.randboss_fixture_profile or render_profile
    local render_rows={}
    local render_cpu=__module_extra_info.randboss_fixture_render_cpu and core.game.fixtureCPU
    local logic_cpu_main,logic_cpu_process,display_cpu_main,display_cpu_process=0,0,0,0
    local quiet=__module_extra_info.randboss_fixture_quiet
    local original_print=_G.print
    if quiet then _G.print=function(...) end end
    local profiler,profile_rows,cpu_rows
    if diagnostics then
        profiler=assert(loadfile("/bootstrap/profile.lua"))()("profile_fixture")
        profile_rows,cpu_rows={},{}
        core.particles.fixtureLocks(true)
    end
    local function clock_cpu()
        local a,b=core.game.fixtureCPU()
        return {a,b}
    end
    local function lock_state() return {core.particles.fixtureLocks()} end
    local talent_report
    if __module_extra_info.randboss_fixture_talent_query_audit then
        talent_report=assert(loadfile("/bootstrap/talent_query_audit.lua"))()(log)
    end
    core.game.forbidIdleMode(true)
    local audit_from=tonumber(__module_extra_info.randboss_fixture_rng_audit) or 0
    local rng_phase
    local function enable_rng_audit()
        if not rng_phase and audit_from>0 and game.turn-initial+1>=audit_from then
            rng_phase=assert(loadfile("/bootstrap/rng_audit.lua"))()(initial,audit_from,log)
        end
    end
    local start=clock()
    game.display=function(self,...)
        if full_view then
            local seen,inside=arena.arenaView(self)
            if seen~=540 or inside~=540 then arena.revealArena(self) end
            local seen2,inside2=arena.arenaView(self)
            assert(seen2==540 and inside2==540,"arena view invalid before draw: "..seen2.."/"..inside2)
        end
        if visual_check then core.particles.fixtureVisualFrame() end
        local before_render,before_render_calls
        if render_profile and profiler then
            local start_diag=clock()
            before_render,before_render_calls=profiler:snapshot()
            diagnostic_ms=diagnostic_ms+clock()-start_diag
        end
        local display_cpu_a,display_cpu_b
        if render_cpu then display_cpu_a,display_cpu_b=render_cpu() end
        local t=clock()
        enable_rng_audit()
        if rng_phase then rng_phase("display") end
        local results
        if render_profile and profiler then results={profiler:scope("render",original_display,self,...)}
        else results={original_display(self,...)} end
        if rng_phase then rng_phase("idle") end
        local frame_dt=clock()-t
        if render_cpu then
            local x,y=render_cpu()
            display_cpu_main=display_cpu_main+x-display_cpu_a
            display_cpu_process=display_cpu_process+y-display_cpu_b
        end
        display_ms=display_ms+frame_dt
        frames=frames+1
        frame_rows[#frame_rows+1]={self.turn-initial,frames,frame_dt}
        if before_render then
            local start_diag=clock()
            local after,after_calls=profiler:snapshot()
            for name,ms in pairs(after) do
                if name:sub(1,7)=="render/" then
                    local delta=ms-(before_render[name] or 0)
                    if delta>0 then render_rows[#render_rows+1]={self.turn-initial,frames,name,delta,(after_calls[name] or 0)-(before_render_calls[name] or 0)} end
                end
            end
            diagnostic_ms=diagnostic_ms+clock()-start_diag
        end
        if visual_check then
            visual_rows[#visual_rows+1]={game.turn-initial,core.particles.fixtureVisual()}
            local seen,inside,mx,my,mw,mh=arena.arenaView(game)
            view_rows[#view_rows+1]={game.turn-initial,seen,inside,mx,my,mw,mh}
        end
        return unpack(results)
    end
    game.tick=function(self)
        depth=depth+1
        enable_rng_audit()
        if rng_phase then rng_phase("tick") end
        local pre_cpu,pre_locks,pre_cost,pre_calls
        if profiler and depth==1 then
            pre_cpu=clock_cpu()
            pre_locks=lock_state()
            pre_cost,pre_calls=profiler:snapshot()
        end
        local logic_cpu_a,logic_cpu_b
        if render_cpu and depth==1 then logic_cpu_a,logic_cpu_b=render_cpu() end
        local t=clock()
        local result
        if profiler and depth==1 then result=profiler:scope("simulation",original,self)
        else result=original(self) end
        local dt=clock()-t
        depth=depth-1
        if depth>0 then return result end
        if rng_phase then rng_phase("idle") end
        logic_ms=logic_ms+dt
        if logic_cpu_a then
            local x,y=render_cpu()
            logic_cpu_main=logic_cpu_main+x-logic_cpu_a
            logic_cpu_process=logic_cpu_process+y-logic_cpu_b
        end
        local step=self.turn-initial
        step_rows[#step_rows+1]={step,dt}
        if profiler then
            local diagnostics_start=clock()
            local post_cpu=clock_cpu()
            local post_locks=lock_state()
            local post_cost,post_calls=profiler:snapshot()
            cpu_rows[#cpu_rows+1]={step,dt,post_cpu[1]-pre_cpu[1],post_cpu[2]-pre_cpu[2],
                post_locks[1]-pre_locks[1],post_locks[2]-pre_locks[2],post_locks[3]-pre_locks[3],
                post_locks[4]-pre_locks[4],post_locks[5]-pre_locks[5],post_locks[6]-pre_locks[6],collectgarbage("count")}
            for k,v in pairs(post_cost) do
                local diff=v-(pre_cost[k] or 0)
                if diff>0 then profile_rows[#profile_rows+1]={step,k,diff,post_calls[k] and (post_calls[k]-(pre_calls[k] or 0)) or 0} end
            end
            diagnostic_ms=diagnostic_ms+clock()-diagnostics_start
        end
        if step~=last and (trace_at[step] or step==ticks or __module_extra_info.randboss_fixture_trace_every_step) then
            local trace_start=clock()
            local dh,a,b,c,e=state(r,false)
            -- Only snapshot outside the timed tick; short worker synchronization
            -- prevents reading the legacy shared SFMT state during a write.
            local rh=locked(function() return md5.sumhexa(rng.getState()) end)
            log("TRACE",step,dh,rh,a,b,c,e)
            diagnostic_ms=diagnostic_ms+clock()-trace_start
        end
        last=step
        if step>=ticks then
            local wall=clock()-start-diagnostic_ms
            self.paused=true
            game.display=original_display
            _G.print=original_print
            if visual_check then
                for _,v in ipairs(visual_rows) do log("VISUAL_FRAME",unpack(v)) end
                for _,v in ipairs(view_rows) do log("VIEW_FRAME",unpack(v)) end
                log("VISUAL_SUMMARY",core.particles.fixtureVisual())
                core.particles.fixtureVisual(false)
            end
            if profiler then
                core.particles.fixtureLocks(false)
                for _,v in ipairs(cpu_rows) do log("CPU_STEP",unpack(v)) end
                for _,v in ipairs(profile_rows) do log("PROFILE_COST",unpack(v)) end
                log("PROFILE_MODE",quiet and "quiet" or "verbose")
            end
            if render_cpu then log("RENDER_CPU_SUMMARY",logic_cpu_main,logic_cpu_process,display_cpu_main,display_cpu_process) end
            if core.display.groundEffectStats then log("GROUND_RENDER_STATS",core.display.groundEffectStats()) end
            if core.particles.fixtureInstanceStats then log("PARTICLE_INSTANCE_STATS",core.particles.fixtureInstanceStats()) end
            if talent_report then talent_report() end
            for _,v in ipairs(render_rows) do log("RENDER_COST",unpack(v)) end
            for _,v in ipairs(frame_rows) do log("TIMING_FRAME",v[1],v[2],("%.6f"):format(v[3])) end
            for _,v in ipairs(step_rows) do log("TIMING_STEP",v[1],("%.6f"):format(v[2])) end
            log("TIMING_SUMMARY",step,("%.6f"):format(wall),("%.6f"):format(logic_ms),
                ("%.6f"):format(display_ms),frames,("%.6f"):format(diagnostic_ms))
            log("DONE",step)
            core.game.exit_engine()
            return true
        end
        if #self.dialogs>0 then error("battle interrupted by dialog") end
        self.paused=false
        return false
    end
    game.paused=false
    core.game.requestNextTick()
end
return {save=save,resume=resume}
