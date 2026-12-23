-- Visual parity of the production Map.displayEffects path, rendered through
-- the real target_fbo shader into nested FBOs. Fixed mask and skin pixels,
-- matching effect order and animation, read back all four RGBA channels.
return function(log)
    local Map = require "engine.Map"
    local Shader = require "engine.Shader"
    local Tiles = require "engine.Tiles"
    local d = core.display
    assert(d.groundEffectClipEnabled and d.groundEffectStats, "ground effect native API missing")
    assert(d.FBOActive(), "ground effect test requires FBO support")
    local state = d.groundEffectClipEnabled()
    local shader = Shader.new("target_fbo")
    assert(shader and shader.shad, "target_fbo shader unavailable")
    local w, h, tile = 480, 320, 32
    local source = assert(d.newFBO(w,h), "source FBO unavailable")
    local destination = assert(d.newFBO(w+48,h+48), "destination FBO unavailable")
    local tile_surface = d.newSurface(16,16)
    tile_surface:erase(150,215,51,93)
    tile_surface:erase(230,30,100,181,2,2,12,9)
    tile_surface:erase(12,72,200,15,0,0,4,14)
    local texture = assert(tile_surface:glTexture(), "test tile texture unavailable")
    local skin1 = assert(assert(Tiles:loadImage("shader_images/retch_effect.png")):glTexture())
    local skin2 = assert(assert(Tiles:loadImage("shader_images/magic_effect.png")):glTexture())
    local function grids(cells)
        local t={}
        for i,p in ipairs(cells) do
            t[p[1]]=t[p[1]] or {}
            t[p[1]][p[2]] = i%3~=0 -- the old renderer uses keys, even false
        end
        return t
    end
    local function rect(x,y,ww,hh)
        local r={}
        for i=x,x+ww-1 do for j=y,y+hh-1 do r[#r+1]={i,j} end end
        return r
    end
    local cases={
        {name="single",cells={{7,5}}},
        {name="small",cells=rect(6,4,3,3)},
        {name="holes",cells={{4,4},{5,4},{6,4},{6,5},{5,6},{4,6},{6,6},{7,6}}},
        {name="disjoint",cells={{3,3},{4,3},{11,6},{12,6}}},
        {name="left-wrap",cells=rect(0,3,3,3)},
        {name="right-wrap",cells=rect(13,3,2,3)},
        {name="top-wrap",cells=rect(5,0,3,2)},
        {name="bottom-wrap",cells=rect(5,8,3,2)},
        {name="corner-wrap",cells=rect(0,0,2,2)},
        {name="outside-left",cells=rect(-2,4,4,2)},
        {name="outside-right",cells=rect(13,5,5,2)},
        {name="full",cells=rect(0,0,15,10)},
        {name="scroll_fractional",cells=rect(6,4,3,3),sx=-9.7,sy=11.8},
        {name="scroll_negative",cells=rect(6,4,3,3),sx=-36.3,sy=-28.45},
        {name="zoom_below",cells=rect(8,5,2,2),zoom=.725,sx=5.25,sy=-6.75},
        {name="zoom_above",cells=rect(4,3,3,2),zoom=1.25,sx=-3.1,sy=7.25},
        {name="animation",cells=rect(5,3,3,3),animate=true},
        {name="consecutive-overlap",cells=rect(5,3,3,3),
            more={rect(7,4,4,3),rect(2,6,2,2)}, animate=true},
        {name="active-scissor-fallback",cells=rect(5,3,3,3),scissor=true},
    }
    local map={
        _map={getScroll=function() return 0,0 end},
        tilesEffects={get=function() return texture end},
        fbo=source, fbo_shader=shader, viewport={width=w,height=h,mwidth=w/tile,mheight=h/tile},
        display_x=14,display_y=18,mx=0,my=0,tile_w=tile,tile_h=tile,
    }
    local function render(c,enabled)
        d.groundEffectClipEnabled(enabled)
        d.groundEffectStats(true)
        map.zoom=c.zoom or 1
        map._map.getScroll=function() return c.sx or 0,c.sy or 0 end
        -- Reuse the exact same effect-keyed table across old/new to ensure
        -- the original pairs/layer order is held constant for overlapping alpha.
        if not c.effectset then
            c.effectset={}
            local function effect(cells)
                local tex={skin1,skin2,cur=1,cnt=0,max=6}
                local e={seen=true,seen_grids=grids(cells),x=7,y=5,radius=16,
                    overlay={zdepth=2,effect_shader=true,effect_shader_tex=tex}}
                c.effectset[e]=true
            end
            effect(c.cells)
            for _,cells in ipairs(c.more or {}) do effect(cells) end
        end
        local n=0
        for e in pairs(c.effectset) do
            n=n+1
            e.overlay.effect_shader_tex.cur=c.animate and 2 or 1
            e.overlay.effect_shader_tex.cnt=c.animate and 4 or 0
        end
        map.z_effects={[2]=c.effectset}
        destination:use(true,.181,.265,.381,.48)
        d.drawQuad(20,30,w-40,h-45,120,50,90,100)
        if c.scissor then
            local _,sh=d.size()
            -- This narrow clip also constrains the mask clear, which can
            -- leave stale source pixels outside it. Native must fallback.
            d.glScissor(true,0,sh-h/2,w/2,h/2)
        end
        Map.displayEffects(map,2,destination,c.animate and 3 or 0)
        -- Sentinel outside the typical effect rectangle: catches leaked
        -- scissor state both when originally disabled and when enabled.
        d.drawQuad(w-35,30,25,25,20,220,225,200)
        if c.scissor then d.glScissor(false) end
        destination:use(false)
        local pixels=assert(destination:groundEffectPixels())
        local passes,clipped,fallback,full,draw=d.groundEffectStats()
        assert(passes==n and clipped+fallback==n and full==w*h*n,
            "unexpected ground effect pass counters")
        if not enabled or c.scissor then assert(clipped==0, "legacy/scissor must fallback") end
        local timing={}
        for e in pairs(c.effectset) do local tex=e.overlay.effect_shader_tex; timing[#timing+1]=tex.cur..":"..tex.cnt end
        return pixels,clipped,full,draw,table.concat(timing,",")
    end
    local function checksum(s)
        local sum=0
        for i=1,#s,251 do sum=(sum+s:byte(i))%2147483647 end
        return sum
    end
    destination:use(true,.181,.265,.381,.48)
    d.drawQuad(20,30,w-40,h-45,120,50,90,100)
    d.drawQuad(w-35,30,25,25,20,220,225,200)
    destination:use(false)
    local blank=destination:groundEffectPixels()
    local clipped,total_full,total_draw=0,0,0
    for _,c in ipairs(cases) do
        -- Ensure known starting mask even when the deliberate scissor clips
        -- the production clear. Real old and new each run from identical state.
        local stale=c.scissor and .67 or 0
        source:use(true,stale,stale,stale,stale); source:use(false)
        local a,_,full,_,atiming=render(c,false)
        source:use(true,stale,stale,stale,stale); source:use(false)
        local b,n,_,draw,btiming=render(c,true)
        if a~=b then
            local unequal,max_delta=0,0
            for i=1,#a do
                local delta=math.abs(a:byte(i)-b:byte(i))
                if delta~=0 then unequal=unequal+1; max_delta=math.max(max_delta,delta) end
            end
            error(("ground effect mismatch %s: %d unequal RGBA bytes, max %d"):format(c.name,unequal,max_delta))
        end
        assert(atiming==btiming, "effect animation timing mismatch")
        if c.name=="single" then assert(a~=blank,"test failed to render a visible overlay") end
        clipped=clipped+n; total_full=total_full+full; total_draw=total_draw+draw
        log("GROUND_CASE",c.name,n,full,draw,checksum(a),#a)
    end
    assert(clipped>0 and total_draw<total_full,"no ground effects exercised the optimized path")
    log("GROUND_CHECKS",#cases,clipped,total_full,total_draw, "rgba_identical")
    d.groundEffectClipEnabled(state)
    d.groundEffectStats(true)
end
