-- Real GL production particle draw and color texture sampling. All phases
-- remain separate; compare each variant with cache disabled/enabled.
return function()
    local Shader=require "engine.Shader"
    local d=core.display
    local frame,clock=core.game.getFrameTime,core.game.getTime
    local now=frame()
    local rng_before=rng.getState()
    local cases={
        {"shockwave2",{"flamesshockwave","flamesshockwave_frostfire","sickwings","darkwings","shockwave"}, {time_factor=4000,shockwaveSpeed=5}, {250,440,650}},
        {"fireflash",{"fireflash","ice_fireflash","bones_explosion_fireflash","corpse_explosion_fireflash","putrescent_pustules_fireflash"}, {time_factor=2000,explosion_time_factor=1200}, {120,500,900}},
        {"fireball",{"fireflash","fireball"}, {time_factor=2000,trail_length=1}, {0}},
    }
    Shader:setParticleMaterialCache(true)
    local p0,m0=Shader:particleMaterialCacheStats()
    local total,visible,pixels,delta,sum,fills,hits=0,0,0,0,0,0,0
    for _,c in ipairs(cases) do
        local name,images,args,phases=unpack(c)
        local textures={}
        for i,img in ipairs(images) do
            textures[i]=assert(assert(d.loadImage("/data/gfx/particles_images/"..img..".png")):glTexture())
        end
        for _,age in ipairs(phases) do
            core.game.getFrameTime=function() return now-age end
            core.game.getTime=function() return now-age end
            local shader=Shader.new(name,table.clone(args),true)
            core.game.getFrameTime,core.game.getTime=frame,clock
            assert(shader.shad and shader._shared_material,name.." shared material unavailable")
            local t={core.particles.fixtureCoordCachePixelCheck(shader.shad,textures)}
            print("@@COORD",name,age,unpack(t))
            assert(t[1] and t[2]>=4 and t[3]>0 and t[5]<=1 and t[7]>0 and t[8]>0 and t[9]==0,name.." exact coordinate-cache check failed")
            total=total+t[2]; visible=visible+t[3]; pixels=pixels+t[4]
            delta=math.max(delta,t[5]); sum=sum+t[6]; fills=fills+t[7]; hits=hits+t[8]
        end
    end
    local prog,mat=Shader:particleMaterialCacheStats()
    assert(prog-p0==2 and mat-m0==3,"fireflash/fireball should share source-linked program")
    assert(rng_before==rng.getState(),"coordinate cache changed gameplay RNG")
    print("@@COORD","PASS",total,visible,pixels,delta,sum,fills,hits,prog-p0,mat-m0,"rng_unchanged")
    Shader:setParticleMaterialCache(false)
end
