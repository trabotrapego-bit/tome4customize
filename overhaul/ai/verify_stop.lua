-- Run with the bundled .win/ai/build/minilua.exe from the workspace root.
local fault,polls,fast
local A={now=function()return 42 end,fast=function(on) fast=on end,
    poll=function() polls=polls+1 end,
    emit=function(r) if r.fault then fault=r.fault end end,flush=function()end}
core={ai=A}
savefile_pipe={pipe={}}
local T={event=function()end,actions=5,ticks=0}
local libs={["mod.class.ai.Trace"]=T,["mod.class.ai.Patrol"]={set=function()end}}
function require(name) return libs[name] or {} end
function print()end
function tostring(x)return x end
local function check(second)
    fault,polls,fast=nil,0,true
    local d=assert(loadfile("overhaul/ai/lua/Driver.lua"))()
    local g={turn=33,paused=true,dialogs={},level={map={}},player={running={}},
        stockTick=function()return true end,onTickEndExists=function()return false end}
    function g.player:enoughEnergy()return true end
    function g:updateFOV()error("perception error") end
    function g.player:runStop()
        assert(not fast and not A.fastRun)
        if second then error("stop error") end
    end
    g.player.x=3
    d.level=g.level
    d.job={c={task="floor"},cost={logic=0,vision=0},at=0,start=2}
    A.fastRun,A.sweep,A.profile=true,true,{}
    d.tick(g)
    assert(fault and fault:find("perception error"))
    assert((fault:find("stop error")~=nil)==second)
    assert(not fast and not A.fastRun and not d.job and not A.sweep and not A.profile)
    assert(d.reason=="error")
    -- No more faults, idle at the next command boundary.
    d.changed,d.phase,d.last=false,"ready",42
    d.needFov,d.lastLevel,d.lastAction=false,g.level,T.actions
    g.player.x=nil
    d.tick(g)
    assert(polls==1)
end
check(false)
check(true)
