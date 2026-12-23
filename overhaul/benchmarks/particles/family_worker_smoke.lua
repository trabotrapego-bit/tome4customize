-- Exercise the real VFS, main-thread definition load and worker generator
-- for every converted particle family (including absent battle-fixture skills).
return function(names)
    local game=game
    local map=game.level.map
    local player=game.player
    local RNG=assert(rng.getState, "state probe unavailable")
    local total,packed,named=0,0,0
    local active={}
    local next_name=1
    local rounds=0
    local function args()
        return {radius=2,tx=3,ty=-2,spread=35,life=17,basenb=120,density=59,
            rm=100,rM=150,gm=20,gM=220,bm=0,bM=200,am=20,aM=180}
    end
    local function spawn(name)
        local before=RNG()
        local p=map:particleEmitter(player.x,player.y,2,name,args())
        assert(p and p.def==name and p.ps,"missing real emitter: "..name)
        assert(RNG()==before,"visual definition changed gameplay RNG: "..name)
        return p
    end
    local function remove(v)
        map:removeParticleEmitter(v.p)
        v.p:dieDisplay()
    end
    local function batch()
        rounds=0
        while #active<12 and next_name<=#names do
            local name=names[next_name]; next_name=next_name+1
            active[#active+1]={name=name,p=spawn(name)}
        end
    end
    local function check()
        rounds=rounds+1
        local before=RNG()
        core.game.sleep(20)
        assert(RNG()==before,"worker advanced gameplay RNG")
        for i=#active,1,-1 do
            local v=active[i]
            local init,uses_packed,live,slots
            if v.p.ps then init,uses_packed,live,slots=v.p.ps:stats() end
            if init and slots>0 and live>0 then
                print("@@FAMILY","LIVE",v.name,uses_packed,live,slots)
                total=total+1
                if uses_packed then packed=packed+1 else named=named+1 end
                remove(v); table.remove(active,i)
            elseif rounds%12==0 then
                -- Extremely short one-shot effects can expire during loading.
                -- Retry only those not yet observed, keeping real VFS+worker.
                remove(v); v.p=spawn(v.name)
            end
        end
        if #active==0 then
            if next_name>#names then
                print("@@FAMILY","PASS",total,packed,named,"gameplay_rng_unchanged")
                assert(total==#names)
                core.game.exit_engine()
                return
            end
            batch()
        elseif rounds>120 then
            for _,v in ipairs(active) do print("@@FAMILY","MISSED",v.name) end
            error("family worker emission timeout")
        end
        game:onTickEnd(check)
    end
    batch()
    game:onTickEnd(check)
end
