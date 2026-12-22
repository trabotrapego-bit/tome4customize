-- The world encounter is still owned by the original game. Only intercept
-- a patrol touching the controlled player, before the world actor is removed.
local Trace=require "mod.class.ai.Trace"
local View=require "mod.class.ai.View"
local M={}
local policy,origin,pending

function M.isPatrol(a)
    local enc=a and a.on_encounter
    -- The anti-magic patrol uses hostile AI, unlike the faction patrols.
    -- The adventurers party also uses hostile AI but is not a patrol.
    return type(enc)=="table" and enc.type=="ambush" and
        (a.type=="patrol" or a.ai=="world_patrol" or a.ai=="world_hostile" and a.hates_arcane and true or false)
end

function M.set(value)
    policy,origin=value,value and game.level or nil
end

local function decision(name)
    if not policy or origin~=game.level then return "ask" end
    if type(policy)=="string" then return policy end
    return (policy.names and policy.names[name:lower()]) or policy.default or "ask"
end

function M.contact(p,target,x,y)
    if p~=game.player or not game.zone.wilderness or not M.isPatrol(target) then return false end
    if pending and pending==game.dialogs[#game.dialogs] then return true end
    local level=game.level
    local m=level.map
    local function valid()
        return game.level==level and game.player==p and not p.dead and not target.dead
            and level:hasEntity(target)==target and target.x==x and target.y==y
            and m(x,y,m.ACTOR)==target and math.max(math.abs(p.x-x),math.abs(p.y-y))<=1
    end
    if not valid() then return true end
    local name=View.clean(target:getName())
    local mode=decision(name)
    local handled=false
    local function finish(fight)
        if handled then return end
        handled=true
        pending=nil
        if not valid() then return end
        local action=fight and "fight" or "skip"
        if fight then
            M.battle=true
            Trace.event("patrol",{name=name,x=x,y=y,choice=action,automatic=mode=="fight"})
            p:aiOriginalWorldEncounter(target,x,y)
        else
            -- Remove the exact actor from the scheduler, entity registry and
            -- map. No death callbacks, drops, rewards or ambush multipliers.
            level:removeEntity(target)
            target.dead=true
            m.clean_fov=true
            Trace.event("patrol",{name=name,x=x,y=y,choice=action,automatic=mode=="skip"})
            game.logPlayer(p,"Skipped patrol: %s.",name)
        end
    end
    if mode=="skip" or mode=="fight" then finish(mode=="fight") return true end
    p:runStop()
    p:restStop()
    local d=require("engine.ui.Dialog"):yesnoLongPopup("Patrol encounter",
        name.."\nFight this patrol? Skipping removes this patrol from the world map without rewards.",
        470,finish,"Fight","Skip patrol",true)
    d.ai_patrol={name=name,x=x,y=y}
    pending=d
    d.ai_patrol_answer=function(fight)
        assert(not handled and pending==d and game.dialogs[#game.dialogs]==d and valid(),"Patrol changed")
        game:unregisterDialog(d)
        finish(fight)
    end
    return true
end

function M.answer(choice)
    local d=game.dialogs[#game.dialogs]
    assert(d and d==pending and d.ai_patrol_answer,"No active patrol question")
    assert(choice=="skip" or choice=="fight","Expected skip or fight")
    d.ai_patrol_answer(choice=="fight")
end

return M
