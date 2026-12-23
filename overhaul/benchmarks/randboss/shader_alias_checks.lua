-- Complete material aliases sharing a fragment source (including rarely
-- observed volumetric presets). Validate interleaved old/new rendered RGBA.
return function()
    local Shader=require "engine.Shader"
    local d=core.display
    local now=core.game.getFrameTime()
    local orig=core.game.getFrameTime
    local rng_before=rng.getState()
    local groups={
        {"spinningwinds_black", {"spinningwinds","spinningwinds2"}},
        {"flamesgeneric", {"flames","sparks"}},
        {"volumetric/continuum_01", {"volumetric/bright_cylinder","volumetric/conic_cylinder",
          "volumetric/dense_cylinder","volumetric/fast_sphere","volumetric/ground_aura",
          "volumetric/horizontal_ellipsoid","volumetric/no_idea_but_looks_cool",
          "volumetric/regular_cylinder","volumetric/sphere","volumetric/thin_ground_aura",
          "volumetric/transparent_cylinder","volumetric/vertical_and_awesome","volumetric/volumetric"}},
    }
    local p0,m0=Shader:particleMaterialCacheStats()
    local dest=assert(d.newFBO(96,96))
    local total=0
    for _,g in ipairs(groups) do
        local src=assert(d.newFBO(64,64))
        local texture=assert(assert(d.loadImage("/data/gfx/particles_images/"..g[1]..".png")):glTexture())
        src:use(true,0,0,0,0); texture:toScreen(0,0,64,64); src:use(false)
        local old,newer={},{}
        for i,name in ipairs(g[2]) do
            local args={noup=i%2==0 and 1 or 2, time_factor=1300+i*170,
                color1={.2+i*.03,.8,.4,.7}, color2={.8,.4,.6,.9}}
            for _,on in ipairs({false,true}) do
                Shader:setParticleMaterialCache(on)
                core.game.getFrameTime=function() return now-250-i*80 end
                local s=Shader.new(name,table.clone(args),true)
                core.game.getFrameTime=orig
                assert(s.shad and (not not s._shared_material)==on,name.." incorrect cache path")
                if on then newer[i]=s else old[i]=s end
            end
        end
        local function draw(s,explicit)
            dest:use(true,.11,.22,.33,.44)
            if explicit then
                s.shad:use(true)
                src:toScreen(8,8,80,80,nil,1,1,1,1,true)
                s.shad:use(false)
            else src:toScreen(8,8,80,80,s.shad,1,1,1,1,true) end
            dest:use(false)
            return dest:groundEffectPixels()
        end
        for i=1,#old do
            local j=#old+1-i
            for _,idx in ipairs({i,j}) do
                local a,b=draw(old[idx]),draw(newer[idx])
                assert(a==b,"alias RGBA mismatch: "..g[2][idx])
                -- Also test the secondary native program_use path for these
                -- shared materials; neither route may leak prior uniforms.
                assert(b==draw(newer[idx],true),"explicit binding mismatch: "..g[2][idx])
                total=total+1
            end
        end
        print("@@ALIAS",#g[2],g[1],"rgba_identical")
    end
    local p,m=Shader:particleMaterialCacheStats()
    assert(p-p0==3 and m-m0==17,"wrong alias program/variant count")
    assert(rng_before==rng.getState(),"alias test changed gameplay RNG")
    print("@@ALIAS","PASS",total,p-p0,m-m0,"rng_unchanged")
    Shader:setParticleMaterialCache(false)
end
