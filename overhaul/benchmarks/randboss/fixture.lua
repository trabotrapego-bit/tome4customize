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
    return digest,alive,actors,projectiles,#game.level.map.effects,lines,order
end
local function liveDetails(r)
    local _,_,_,_,_,actors,order=state(r,false)
    local function aid(a)
        if type(a)~="table" then return "" end
        return table.concat({scalar(a.arena_slot),scalar(a.name),scalar(a.x),scalar(a.y)},":")
    end
    local extras,projectiles,effects={},{},{}
    for i,a in ipairs(r) do
        extras[i]=table.concat({aid(a.ai_target and a.ai_target.actor),scalar(a.energyBase),scalar(a.global_speed),
            record(a.tmp,2),record(a.turn_procs,2),record(a.ai_state and a.ai_state.target_last_seen,2),record(a.ai_state and a.ai_state._talent_stats,3)}, "|")
    end
    for _,e in ipairs(game.level.e_array) do
        local d=type(e.project)=="table" and e.project.def
        if d then
            local line=d.typ and d.typ.line_function
            local ln={}
            if line and line.export then
                local vals={line:export()}
                for i,v in ipairs(vals) do ln[i]=type(v)=="table" and record(v,2) or scalar(v) end
            end
            projectiles[#projectiles+1]=table.concat({aid(e.src),scalar(e.name),scalar(e.x),scalar(e.y),record(e.energy,1),
                scalar(d.x),scalar(d.y),scalar(d.start_x),scalar(d.start_y),type(d.damtype)=="function" and "function" or scalar(d.damtype),
                record(d.dam,2),table.concat(ln,",")}, "|")
        end
    end
    for _,e in ipairs(game.level.map.effects) do
        local callback={}
        if type(e.update_fct)=="function" then
            local info=debug.getinfo(e.update_fct,"S")
            callback[1]=scalar(info.source)..":"..scalar(info.linedefined)
            for i=1,40 do
                local name,v=debug.getupvalue(e.update_fct,i)
                if not name then break end
                callback[#callback+1]=name..":"..type(v)..":"..(type(v)=="table" and aid(v) or scalar(v))
            end
        end
        effects[#effects+1]=table.concat({aid(e.src),scalar(e.x),scalar(e.y),scalar(e.radius),scalar(e.duration),
            scalar(e.damtype),scalar(e.oh_talent),scalar(e.selffire),scalar(e.friendlyfire),record(e.dam,2),record(e.grids,2),
            table.concat(callback,",")}, "|")
    end
    return {actors=actors,order=order,extras=extras,projectiles=projectiles,effects=effects}
end
local function fovDetails()
    local out, invalid, n={},0,0
    local function actorId(a)
        if type(a)~="table" then return type(a) end
        return table.concat({scalar(a.__CLASSNAME),scalar(a.arena_slot),scalar(a.name),scalar(a.x),scalar(a.y),type(a.reactionToward)},":")
    end
    for _,a in ipairs(game.level.e_array) do
        if a.__is_actor then
            local row={actorId(a)}
            local fov=a.fov or {}
            for _,b in ipairs(fov.actors_dist or {}) do
                n=n+1
                if type(b.reactionToward)~="function" then invalid=invalid+1 end
                row[#row+1]=actorId(b)..(b==a and ":self" or "")
            end
            local sight={}
            for b,value in pairs(a.can_see_cache or {}) do
                sight[#sight+1]=actorId(b)..":"..record(value,2)..":"..(b==a and "self" or "")
            end
            table.sort(sight)
            row[#row+1]="sight="..table.concat(sight,",")
            out[#out+1]=table.concat(row,"|")
        end
    end
    return out, invalid, n
end
local function checkFov(label,before)
    local rows,invalid,n=fovDetails()
    local diff=0
    if before then
        for i=1,math.max(#rows,#before) do
            if rows[i]~=before[i] then
                diff=diff+1
                if diff<=3 then log("V17_FOV_DIFF",i,scalar(before[i]):sub(1,350),scalar(rows[i]):sub(1,350)) end
            end
        end
    end
    log("V17_FOV",label,#rows,n,invalid,before and diff or "-")
    return rows
end
local function compareDetails(before,after)
    for _,key in ipairs({"actors","order","extras","projectiles","effects"}) do
        local a,b=before[key],after[key]
        local diff,n=0,math.max(#a,#b)
        for i=1,n do
            if a[i]~=b[i] then
                diff=diff+1
                if diff<=3 then log("V16_RELOAD_FIELD_DIFF",key,i,tostring(a[i]):sub(1,2000),tostring(b[i]):sub(1,2000)) end
            end
        end
        log("V16_RELOAD_FIELD_COUNTS",key,#a,#b,diff)
    end
end
local function checkStress(stress,r,label)
    local counts={}
    local max_hp_error=0
    local function hpEqual(a,b)
        local err=math.abs(a-b)
        max_hp_error=math.max(max_hp_error,err)
        return err <= (label=="save" and 0 or 1e-7)
    end
    for i,a in ipairs(r) do
        local s=assert(stress.roster[i],"stress roster missing slot")
        assert(s.slot==i and a.arena_slot==i and a.descriptor.classes[1]==s.class
            and #a.descriptor.classes==1 and a.subtype==s.race and a.x==s.x and a.y==s.y
            and hpEqual(a.life,s.life) and hpEqual(a.max_life,s.max_life) and hpEqual(s.life,s.life_before+stress.hp_bonus)
            and hpEqual(s.max_life,s.max_before+stress.hp_bonus),"stress roster mismatch at slot "..i.." hp="..scalar(a.life).."/"..scalar(s.life).." error="..scalar(max_hp_error))
        counts[s.class]=(counts[s.class] or 0)+1
    end
    assert(#stress.roster==#r,"stress roster length mismatch")
    for c,n in pairs(stress.counts) do assert(counts[c]==n,"stress class count mismatch: "..c) end
    for c,n in pairs(counts) do assert(stress.counts[c]==n,"unexpected class: "..c) end
    log("STRESS_CHECK",label,#r,stress.balanced,stress.hp_bonus,scalar(max_hp_error))
end

local function save(n,seed,options)
    assert(game.save_name=="ArenaObserver","fixture must use the isolated observer")
    game.paused=true
    -- Schedule after the birth screen's initial automatic save and UI loading.
    game:onTickEnd(function()
        local r,stress=arena.populate(n,seed,true,options)
        if stress then
            checkStress(stress,r,"save")
            log("STRESS_SPEC",stress.balanced,stress.hp_bonus)
            for _,c in ipairs(stress.excluded or {}) do log("STRESS_EXCLUDED",c) end
            local keys={}
            for c in pairs(stress.counts) do keys[#keys+1]=c end
            table.sort(keys)
            for _,c in ipairs(keys) do log("STRESS_COUNT",c,stress.counts[c]) end
            for _,e in ipairs(stress.roster) do
                log("STRESS_BOSS",e.slot,e.class,e.race,e.x,e.y,scalar(e.life_before),
                    scalar(e.max_before),scalar(e.life),scalar(e.max_life))
            end
        end
        game.paused=true
        assert(game.player:enoughEnergy(),"observer would auto-unpause")
        local digest,alive=state(r,true)
        assert(alive==n)
        local snapshot=rng.getState()
        local f={version=1,n=n,seed=seed,turn=game.turn,rng=snapshot,pre_digest=digest,stress=stress}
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
    if game.__combat_rng_restored then
        assert(rng.getState()==f.rng,"disk game RNG restore differs from stored pre-save state")
        log("DISK_RNG_RESTORED",md5.sumhexa(rng.getState()))
    end
    game.paused=true
    if not f.checkpoint then assert(game.player:enoughEnergy(),"observer would auto-unpause") end
    arena.registerFactions(f.n)
    -- Summoned clones can inherit arena_slot. The live benchmark already
    -- tracks original Boss references; save those exact references at a
    -- midbattle checkpoint rather than searching the mixed active roster.
    local r=f.checkpoint and assert(f.roster_refs,"checkpoint lacks original boss references") or roster(f.n)
    if f.checkpoint then
        assert(#r==f.n,"checkpoint roster length mismatch")
        local seen={}
        for i,a in ipairs(r) do
            assert(a.arena_slot==i and not seen[a] and not a.dead and game.level:hasEntity(a),"invalid original checkpoint slot "..i)
            seen[a]=true
        end
    elseif f.stress then checkStress(f.stress,r,"resume") end
    local probe=__module_extra_info.randboss_fixture_map_identity_save and "save" or __module_extra_info.randboss_fixture_map_identity_reload and "reload"
    if probe=="save" or probe=="reload" then
        local actor=r[1]
        local map=game.level.map
        if probe=="save" then
            local x,y
            for xx=1,map.w-2 do
                for yy=1,map.h-2 do
                    if not map(xx,yy,Map.ACTOR) and not map:checkEntity(xx,yy,Map.TERRAIN,"block_move") then x,y=xx,yy break end
                end
                if x then break end
            end
            assert(x and y)
            local D=require "engine.DamageType"
            local n=#map.effects
            local a=map:addEffect(actor,x,y,2,D.PHYSICAL,0,0,5,nil,nil,nil,false,false)
            local b=map:addEffect(actor,x,y,2,D.PHYSICAL,0,0,5,nil,nil,nil,false,false)
            assert(a~=b and map.effects[n+1]==a and map.effects[n+2]==b)
            actor.__map_identity_probe={map_index=n+1,handle=a,keys={[a]=true}}
            -- Cross-member self reference and owner backlink. Distinct identical
            -- map effects must not be merged merely by comparing field values.
            a.probe_backlink=actor
            a.probe_self=a
            f.rng=rng.getState()
            game:saveGame()
            savefile_pipe:forceWait()
            assert(rng.getState()==f.rng)
            log("MAP_IDENTITY_PROBE_SAVE",n+1,a.__CLASSNAME,b.__CLASSNAME)
        else
            local p=assert(actor.__map_identity_probe)
            local a,b=map.effects[p.map_index],map.effects[p.map_index+1]
            assert(a and b and a~=b and p.handle==a and p.keys[a] and not p.keys[b])
            assert(a.probe_backlink==actor and a.probe_self==a)
            assert(a.duration==2 and b.duration==2 and a.x==b.x and a.y==b.y and a.dam==b.dam)
            local n=#map.effects
            map:removeEffect(p.handle)
            assert(#map.effects==n-1 and map.effects[p.map_index]==b)
            map:processEffects(false)
            assert(b.duration==1 and map.effects[p.map_index]==b)
            log("MAP_IDENTITY_PROBE_RELOAD","distinct_identity","key_backlink_self","remove_first_only","remaining_ticks")
        end
        core.game.exit_engine()
        return
    end
    local pairs_checked=0
    for _,a in ipairs(r) do for _,b in ipairs(r) do
        if a~=b then
            if not f.checkpoint then assert(a:reactionToward(b)<0,"lost hostile faction") end
            pairs_checked=pairs_checked+1
        end
    end end
    arena.installSpectator(game,game.player,f.checkpoint)
    if f.checkpoint then
        local n,broken=0,0
        local canonical=require("mod.class.interface.Archery").archery_projectile
        for _,e in ipairs(game.level.e_array) do
            local d=type(e.project)=="table" and e.project.def
            if d and d.tg and d.tg.archery and type(d.damtype)=="function" then
                n=n+1
                if d.damtype~=canonical then
                    local info=debug.getinfo(d.damtype,"S")
                    if info and info.source:match("mod/class/interface/Archery%.lua$") then broken=broken+1 end
                end
            end
        end
        assert(broken==0,"old Archery projectile callback still present")
        log("V16_RELOADED_ARCHERY",n,broken)
    end
    local full_view=__module_extra_info.randboss_fixture_fullview
    if arena.arenaView then log("VIEW_BEFORE",arena.arenaView(game)) end
    if full_view then
        arena.lockArenaView(game,f.checkpoint)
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
    if __module_extra_info.randboss_fixture_determinism_checks then
        local before = rng.getState()
        local seen = {}
        for i=1,512 do
            local token=util.metadataUUID()
            assert(#token==36 and token:sub(15,15)=="4" and not seen[token])
            seen[token]=true
        end
        local a=r[1]
        local count=0
        local values={-100,-1,-0.01,0,0.01,0.1,0.5,0.99,1,2,100,0/0}
        local speeds={0.1,0.5,1,2,10}
        local function run()
            for _,v in ipairs(values) do for _,speed in ipairs(speeds) do
                local d=a:aiBoundDepletion(v,speed)
                assert(d==d and d>=0 and d<math.huge)
                if v>=0 and v<=1 then assert(d==v/math.max(0.001,1-v)*speed) end
                if not (v>0) then assert(d==0) end
                local want=math.max(0,a:combatLimit(d,10,0.1,0.1/0.9,2,0.685/0.315))
                assert(want==want and want>=0 and want<=10)
                count=count+1
            end end
        end
        -- Exercise interpreter and warmed trace separately, on the actual VM.
        if jit then jit.off(run,true) end
        run()
        if jit then jit.on(run,true) end
        for i=1,30 do run() end
        assert(a:aiBoundFraction(100,100)==1 and a:aiBoundFraction(120,100)==1
            and a:aiBoundFraction(-20,100)==0 and a:aiBoundFraction(0,0)==1)
        assert(a:combatLimit(-0.5,3,0,0,1,5)==a:combatLimit(0,3,0,0,1,5),
            "negative Catalepsy duration curve must clamp to zero")
        local probe=setmetatable({dispel_sustains_immune=0.45,dispel_immune=0,all_bad_immune=0,
            negative_status_effect_immune=false},{__index=a})
        for i=1,128 do assert(probe:canBeChance("dispel_sustains")==55) end
        assert(rng.getState()==before,"AI probability prediction consumed battle RNG")
        local _,chance=probe:canBe("dispel_sustains")
        assert(chance==55 and rng.getState()~=before,"real partial immunity must still roll")
        rng.setState(before)
        log("V16_STATUS_CHANCE",128,"55pct_preview_unchanged","real_roll_consumes_rng")
        assert(rng.getState()==before,"metadata or finite score checks consumed combat RNG")
        log("V16_BOUNDARIES",count,"interpreted_and_warm","512_unique_metadata_UUIDs","RNG_unchanged")
    end
    if __module_extra_info.randboss_fixture_presentation_checks and not f.checkpoint then
        local start_rng=rng.getState()
        local function sequence(t,fn)
            local out={}
            for k,v in fn(t) do out[#out+1]=type(k)..":"..tostring(k).."="..tostring(v) end
            return table.concat(out,"|")
        end
        local pa,pb={},{}
        for _,k in ipairs({"z",4,false,"a",true,1}) do pa[k]=tostring(k) end
        for _,k in ipairs({1,true,"a",false,4,"z"}) do pb[k]=tostring(k) end
        assert(sequence(pa,table.stableScalarPairs)==sequence(pb,table.stableScalarPairs),"scalar order depends on insertion")
        for i=1,64 do
            local before=rng.getState()
            local a=rng.tableIndex(pa); local after=rng.getState()
            rng.setState(before)
            assert(rng.tableIndex(pb)==a and rng.getState()==after,"dictionary lottery depends on insertion")
        end
        local d1,d2={[7]=1,[3]=4,[5]=2,[4]=false},{[4]=false,[5]=2,[3]=4,[7]=1}
        assert(sequence(d1,table.gridOrderedPairs)==sequence(d2,table.gridOrderedPairs))
        assert(sequence(d1,table.gridOrderedPairs)=="number:3=4|number:4=false|number:5=2|number:7=1")
        local sparse={[1000000]=5,[-10]=2,[0]=3}
        assert(sequence(sparse,table.gridOrderedPairs)=="number:-10=2|number:0=3|number:1000000=5")
        local mutation={a=1,b=2,c=3}; local iterated={}
        for k in table.stableScalarPairs(mutation) do
            iterated[#iterated+1]=k
            if k=="a" then mutation.b=nil mutation.d=4 end
        end
        assert(table.concat(iterated)=="ac","callback iteration must skip removed and defer new keys")
        rng.setState(start_rng)
        log("DETERMINISTIC_ITERATORS",64,"mixed_scalar","dense_sparse_grid","mutation")
        assert(core.particles.visualCall, "native visual scope required")
        local t={"a","b","c"}
        local a,b=rng.visualTable(t)
        assert(t[b]==a, "visualTable dropped second result")
        assert(rng.visualTableRemove(t) and #t==2, "visualTableRemove failed")
        for i=1,32 do
            assert(rng.visualRange(1,4)>=1)
            assert(rng.visualFloat(0,1)>=0)
            assert(rng.visualChance(1))
            assert(rng.visualPercent(100))
            assert(rng.visualAvg(1,4,3)>=1)
        end
        local ok=pcall(rng.visual,function() rng.range(1,100); error("test visual error") end)
        assert(not ok, "visual error lost")
        -- Blood splatters clone terrain entities and so allocate UIDs; verify same
        -- cosmetic event is independent even of heavy intervening visual draws.
        local blood=require("engine.interface.BloodyDeath").bloodyDeath
        local real_map=game.level.map
        local function runBlood()
            local changes={}
            local tile={block_move=true,block_sight=true}
            function tile:clone(attrs)
                attrs.block_move=self.block_move
                attrs.block_sight=self.block_sight
                return attrs
            end
            game.level.map=setmetatable({}, {__call=function(_,x,y,layer,replacement)
                assert(layer==Map.TERRAIN)
                if replacement then
                    assert(replacement.block_move and replacement.block_sight,"terrain semantics lost")
                    changes[#changes+1]=table.concat({x,y,replacement.tint_r or replacement.color_r},":")
                else return tile end
            end})
            local good,err=pcall(function()
                for i=1,32 do
                    blood({name="visual-test-"..i,x=5+i%4,y=6,has_blood=true},true,33)
                end
            end)
            game.level.map=real_map
            assert(good,err)
            assert(#changes>0 and #changes<96,"blood probability branch not exercised")
            return table.concat(changes,","),#changes
        end
        local stains,nstains=runBlood()
        for i=1,128 do rng.visualRange(1,1000) end
        assert(runBlood()==stains, "blood event affected by frame RNG")
        assert(rng.getState()==start_rng,"extended presentation probes consumed gameplay RNG")
        log("PRESENTATION_EXTENDED",nstains,"deterministic_blood","helpers","native_scope")
        -- Exercise the actual ToME visibility calculation (two partial
        -- detection tests plus final roll), using isolated entities. No combat
        -- actor, map object, or player attribute is touched.
        local Actor=require "mod.class.Actor"
        local function attr(a,k) return a[k] end
        local observer=setmetatable({player=true,attr=attr,combatSeeInvisible=function() return 50 end,
            combatSeeStealth=function() return 50 end,x=1,y=1},{__index=Actor})
        local seen_calls=0
        local target=setmetatable({name="visual-invisibility-probe",__is_actor=true,x=2,y=2,
            attr=attr,invisible=50,stealth=60,inc_stealth=0,_mo={onSeen=function() seen_calls=seen_calls+1 end}},
            {__index=Actor})
        observer:resetCanSeeCache()
        local start_vis_rng=rng.getState()
        local seen,chance=observer:canSeeForPresentation(target)
        assert(type(seen)=="boolean" and chance>0 and chance<100,"partial visibility branch not exercised")
        assert(rng.getState()==start_vis_rng,"log/minimap visibility consumed gameplay RNG")
        assert(not observer.can_see_cache[target] and seen_calls==0,"presentation primed gameplay or touched sprite")
        local cached,cached_chance=observer:canSeeForPresentation(target)
        assert(cached==seen and cached_chance==chance,"presentation cache miss")
        local played,played_chance=observer:canSee(target)
        assert(rng.getState()~=start_vis_rng and seen_calls==1,"gameplay visibility not independently sampled")
        local reused,reused_chance=observer:canSeeForPresentation(target)
        assert(reused==played and reused_chance==played_chance,"real gameplay result not reused")
        rng.setState(start_vis_rng)
        observer:resetCanSeeCache()
        assert(not observer.can_see_cache[target] and not observer.can_see_presentation_cache[target],"viewer invalidation leak")
        observer:canSeeForPresentation(target)
        local real_entities,real_map=game.level.entities,game.level.map
        game.level.entities={observer}
        game.level.map={updateMap=function() end}
        local ok,err=pcall(target.resetCanSeeCacheOf,target)
        game.level.entities,game.level.map=real_entities,real_map
        assert(ok,err)
        assert(not observer.can_see_presentation_cache[target],"target invalidation leak")
        assert(rng.getState()==start_vis_rng,"presentation invalidation consumed gameplay RNG")
        log("PRESENTATION_VISIBILITY",chance,"separate_cache","gameplay_unchanged","invalidation")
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
        -- Same-distance targets from actor-keyed maps are common in pull/area
        -- effects. Reverse insertion, then compare grid identities and order.
        local da,db={},{}
        for i=1,400 do
            local act=r[i]
            da[act]={target=act,x=act.x,y=act.y,dist=(act.x+act.y)%8}
        end
        for i=400,1,-1 do
            local act=r[i]
            db[act]={target=act,x=act.x,y=act.y,dist=(act.x+act.y)%8}
        end
        local function checkDistanceOrder(descending)
            local dx,dy=table.actorGridValuesByDistance(da,descending),table.actorGridValuesByDistance(db,descending)
            assert(#dx==400 and #dy==400)
            for i=1,400 do
                assert(dx[i].target==dy[i].target,"tied projection order differs")
                if i>1 then
                    local previous,current=dx[i-1],dx[i]
                    local ordered = descending and previous.dist>current.dist or not descending and previous.dist<current.dist
                    assert(ordered or previous.dist==current.dist and (previous.x<current.x or previous.x==current.x and previous.y<current.y),"projection order not total")
                end
            end
            local saved_rng=rng.getState()
            local picks={}
            for i=1,16 do picks[i]=rng.table(dx).target end
            rng.setState(saved_rng)
            for i=1,16 do assert(rng.table(dy).target==picks[i],"random target index mapped differently") end
            rng.setState(saved_rng)
        end
        checkDistanceOrder(false)
        checkDistanceOrder(true)
        log("PROJECTION_TIE_CHECK",400,"ascending_descending_captured_xy","same_rng_target")
        -- Suffer For Me and necromancer recall draw from unordered
        -- minion maps. Same RNG index must refer to the same minion;
        -- detached party actors use their preexisting sequence as a fallback.
        local forward={r[1],r[2],r[3],r[4],{name="minion"},{name="minion"}}
        local rev={}
        for i=#forward,1,-1 do rev[#rev+1]=forward[i] end
        local sequence={}
        for i,m in ipairs(forward) do sequence[i]=m end
        table.actorLotteryGridOrder(forward,sequence)
        table.actorLotteryGridOrder(rev,sequence)
        for i=1,#forward do assert(forward[i]==rev[i],"minion lottery ordering differs") end
        local saved_rng=rng.getState()
        local selected={}
        while #forward>0 do selected[#selected+1]=rng.tableRemove(forward) end
        rng.setState(saved_rng)
        for i=1,#selected do assert(rng.tableRemove(rev)==selected[i],"minion lottery choice differs") end
        rng.setState(saved_rng)
        log("MINION_LOTTERY_CHECK",#selected,"same_candidate_and_draw_order")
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
    if core.particles.fixtureGeneratorStats then core.particles.fixtureGeneratorStats(true) end
    if core.particles.fixtureCoordCacheStats then core.particles.fixtureCoordCacheStats(true) end
    local rng_hash=locked(captureRestore)
    math.randomseed(f.seed)
    -- Isolated on a disposable save clone. Meteor effects must resolve in
    -- the talent action even if its visual emitter is removed immediately.
    if __module_extra_info.randboss_fixture_meteor_check then
        local src
        for _,a in ipairs(r) do if a.descriptor.classes[1]=="Paradox Mage" then src=a break end end
        assert(src,"meteor check requires a Paradox Mage")
        local talent=assert(src:getTalentFromId(src.T_ANOMALY_METEOR))
        local map=game.level.map
        local old_project,raw_project=src.project,rawget(src,"project")
        local old_emit,raw_emit=map.particleEmitter,rawget(map,"particleEmitter")
        local meteor,projects=nil,0
        src.project=function(self,...)
            projects=projects+1
            return old_project(self,...)
        end
        map.particleEmitter=function(self,x,y,radius,def,...)
            local e=old_emit(self,x,y,radius,def,...)
            if def=="meteor" then meteor=e end
            return e
        end
        assert(talent.doAction(src,talent),"meteor action failed")
        src.project=raw_project
        map.particleEmitter=raw_emit
        assert(meteor and not meteor.on_remove,"meteor retains gameplay callback on visual emitter")
        assert(projects>=2,"meteor action did not resolve damage and stun immediately")
        local before=rng.getState()
        local dh=state(r,false)
        assert(map:removeParticleEmitter(meteor))
        map:removeParticleEmitters()
        assert(rng.getState()==before and state(r,false)==dh,"meteor removal changed battle state")
        log("METEOR_LOGIC_CHECK",projects,"impact_in_action","remove_rng_and_state_unchanged")
        core.game.exit_engine()
        return
    end
    log("READY",f.n,f.turn,pre_digest,digest,rng_hash,pairs_checked,config.settings.particles_density)
    log("TRACE",0,digest,rng_hash,alive,actors,projectiles,effects)
    if f.checkpoint then
        local dh,na,nb,nc,nd=state(r,false)
        log("V16_RELOAD_INITIAL",f.turn,dh,rng_hash,na,nb,nc,nd)
        if f.detail_snapshot then compareDetails(f.detail_snapshot,liveDetails(r)) end
        checkFov("reload",f.fov_snapshot)
    end
    local initial=f.turn
    local state_from=tonumber(__module_extra_info.randboss_fixture_state_audit) or 0
    local state_audit
    if state_from>0 then
        state_audit=assert(loadfile("/bootstrap/state_audit.lua"))()(initial,state_from,log)
        state_audit(0)
    end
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
    local check_render_rng=__module_extra_info.randboss_fixture_presentation_checks
    local checked_render_frames=0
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
    if core.fov.projection_geometry_cache then core.fov.projection_geometry_cache(nil,true) end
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
        local before_display_rng
        if check_render_rng then
            local diag=clock()
            before_display_rng=rng.getState()
            diagnostic_ms=diagnostic_ms+clock()-diag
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
        if before_display_rng then
            local diag=clock()
            assert(rng.getState()==before_display_rng,"display consumed gameplay RNG at tick "..(self.turn-initial))
            checked_render_frames=checked_render_frames+1
            diagnostic_ms=diagnostic_ms+clock()-diag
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
        if state_audit then state_audit(step) end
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
            if audit_from>0 and (step==audit_from or step==audit_from-1) then
                local details=liveDetails(r)
                for i,v in ipairs(details.actors) do log("V17_STEP_ACTOR",step,i,v) end
                for i,v in ipairs(details.extras) do log("V17_STEP_EXTRA",step,i,v) end
                for i,v in ipairs(details.order) do log("V19_STEP_ORDER",step,i,v) end
                for i,v in ipairs(details.effects) do log("V19_STEP_EFFECT",step,i,v) end
                for i,v in ipairs(details.projectiles) do log("V19_STEP_PROJECTILE",step,i,v) end
                checkFov("after_audited_step")
            end
            diagnostic_ms=diagnostic_ms+clock()-trace_start
        end
        last=step
        local save_at=tonumber(__module_extra_info.randboss_fixture_save_at) or 0
        if step==save_at and step>0 and not f.test_saved then
            local function pending(label)
                local pending_set=self.on_tick_end_custom or self.on_tick_end
                local n=pending_set and #pending_set.fcts or 0
                log("V16_PENDING_TICK_END",label,n)
                for i=1,n do
                    local info=debug.getinfo(pending_set.fcts[i],"S")
                    log("V16_PENDING_CALLBACK",label,i,info.source,info.linedefined)
                end
            end
            local function checkpoint(phase)
                pending(phase)
            local before=rng.getState()
            local before_state=state(r,false)
            local old_turn,old_digest,old_rng,old_checkpoint,old_refs,old_details,old_phase=f.turn,f.pre_digest,f.rng,f.checkpoint,f.roster_refs,f.detail_snapshot,f.boundary_phase
            local old_paused=self.paused
            local old_fov=f.fov_snapshot
            f.fov_snapshot=checkFov("save")
            f.turn=self.turn; f.pre_digest=state(r,true); f.rng=before; f.checkpoint=true; f.test_saved=true; f.roster_refs=r; f.detail_snapshot=liveDetails(r); f.boundary_phase=phase
            self.paused=true
            self:saveGame()
            savefile_pipe:forceWait()
            self.paused=old_paused
            f.turn=old_turn; f.pre_digest=old_digest; f.rng=old_rng; f.checkpoint=old_checkpoint; f.roster_refs=old_refs; f.detail_snapshot=old_details; f.boundary_phase=old_phase; f.fov_snapshot=old_fov
            assert(self.turn==initial+step,"turn advanced while saving")
            assert(before==rng.getState(),"real save consumed gameplay RNG")
            assert(before_state==state(r,false),"real save changed battle state")
            log("V16_REAL_SAVE",step,before_state,md5.sumhexa(before),"RNG_state_unchanged",phase)
            end
            if __module_extra_info.randboss_fixture_save_boundary then
                pending("before_boundary")
                self:onTickEnd(function() checkpoint("after_previous_tick_end_callbacks") end)
            else
                checkpoint("before_tick_end_callbacks")
            end
        end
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
            if check_render_rng then log("DISPLAY_RNG_CHECKED",checked_render_frames,"unchanged") end
            if render_cpu then log("RENDER_CPU_SUMMARY",logic_cpu_main,logic_cpu_process,display_cpu_main,display_cpu_process) end
            local AP=require "engine.interface.ActorProject"
            if AP.projectTerrainCacheStats then log("TERRAIN_RANGE_STATS", AP.projectTerrainCacheStats()) end
            if core.fov.projection_geometry_cache then log("RANGE_CACHE_STATS",core.fov.projection_geometry_cache()) end
            if core.shader.materialStats then
                log("SHADER_MATERIAL_STATS",require("engine.Shader"):particleMaterialCacheStats())
                log("SHADER_MATERIAL_SWITCHES",core.shader.materialStats())
            end
            if core.display.groundEffectStats then log("GROUND_RENDER_STATS",core.display.groundEffectStats()) end
            if core.particles.fixtureInstanceStats then log("PARTICLE_INSTANCE_STATS",core.particles.fixtureInstanceStats()) end
            if core.particles.fixtureGeneratorStats then log("PARTICLE_GENERATOR_STATS",core.particles.fixtureGeneratorStats()) end
            if core.particles.fixtureCoordCacheStats then log("PARTICLE_COORD_CACHE_STATS",core.particles.fixtureCoordCacheStats()) end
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
return {save=save,resume=function(...)
    local ok, err=pcall(resume,...)
    if not ok then
        log("V16_FIXTURE_ERROR",err)
        core.game.exit_engine()
    end
end}
