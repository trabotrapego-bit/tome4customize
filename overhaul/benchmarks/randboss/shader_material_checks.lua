-- Targeted real-GL validation, no combat fixture and no timed 400-boss run.
return function()
    local Shader = require "engine.Shader"
    local d = core.display
    local now = core.game.getFrameTime()
    local time = core.game.getFrameTime
    local rng_before = rng.getState()
    local function new(name,args,cache,phase)
        Shader:setParticleMaterialCache(cache)
        core.game.getFrameTime=function() return now-phase end
        local s=Shader.new(name,table.clone(args),true)
        core.game.getFrameTime=time
        assert(s.shad and (not not s._shared_material)==cache, "wrong material path")
        return s
    end
    local cases = {
        {"healing","healarcane",
            {time_factor=2000,beamsCount=16,circleDescendSpeed=2.4,noup=0,
             beamColor1={1,.08,.12,1},beamColor2={.9,.61,.11,.8},circleColor={1,.8,.3,.75}},
            {time_factor=1700,beamsCount=9,circleDescendSpeed=3.1,noup=1,
             beamColor1={.2,.8,1,.7},beamColor2={.31,1,.64,.5},circleColor={.3,.4,1,.4}}},
        {"tentacles","tentacles_shader/original_tentacles_1",
            {time_factor=1400,appearTime=.8,noup=0,backgroundLayersCount=1},
            {time_factor=800,appearTime=.35,noup=1,backgroundLayersCount=2,wobblingType=0}},
        {"rotatingshield","rotating_shield",
            {time_factor=1200,noup=1,appearTime=.25,cylinderRadius=.43},
            {time_factor=700,noup=2,appearTime=.25,cylinderRadius=.38,cylinderRotationSpeed=1.7}},
    }
    local dest=assert(d.newFBO(128,128))
    local function render(source,s)
        dest:use(true,.11,.22,.33,.44)
        source:toScreen(16,16,96,96,s.shad,1,1,1,1,true)
        dest:use(false)
        return assert(dest:groundEffectPixels())
    end
    dest:use(true,.11,.22,.33,.44); dest:use(false)
    local blank=dest:groundEffectPixels()
    core.shader.materialStats(true)
    local total=0
    for _,c in ipairs(cases) do
        local name,img,a,b=unpack(c)
        local texture=assert(assert(d.loadImage("/data/gfx/particles_images/"..img..".png")):glTexture())
        local source=assert(d.newFBO(128,128))
        source:use(true,0,0,0,0); texture:toScreen(0,0,128,128); source:use(false)
        local old,newer={},{}
        local specs=name=="rotatingshield" and {{a,750},{b,900},{a,1550},{b,1250}}
            or {{a,130},{b,400},{a,420},{b,180}}
        for i,spec in ipairs(specs) do old[i]=new(name,spec[1],false,spec[2]); newer[i]=new(name,spec[1],true,spec[2]) end
        local outputs={}
        -- Force alternation and back-to-back material re-use, with distinct
        -- emitter phases. Compare all four channels, after blending.
        for _,i in ipairs({1,2,3,1,3,4,2,2,1,3}) do
            local x,y=render(source,old[i]),render(source,newer[i])
            assert(x==y, name.." RGBA mismatch variant "..i)
            outputs[i]=x; total=total+1
        end
        assert(outputs[1]~=blank,name.." was blank")
        assert(outputs[1]~=outputs[2],name.." variant difference absent")
        assert(outputs[1]~=outputs[3],name.." phase difference absent")
        print("@@MATERIAL","CASE",name,"rgba_identical","independent_phase",#outputs[1])
    end
    local prog,variants=Shader:particleMaterialCacheStats()
    local switches,hits=core.shader.materialStats()
    assert(prog==3 and variants==6,"unexpected program/material count")
    assert(switches>0 and hits>0,"no native material switches/reuse")
    assert(rng_before==rng.getState(),"material test consumed gameplay RNG")
    print("@@MATERIAL","PASS",total,prog,variants,switches,hits,"rng_unchanged")
    Shader:setParticleMaterialCache(false)
end
