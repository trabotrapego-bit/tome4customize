-- Exclusive timing: charge only the innermost measured call.
-- GPL-3.0-or-later
local now=core.game.benchClock or core.game.fixtureClock
local function setup(mode)
    local group,root,last
    local proj_scope
    local projection_audit=__module_extra_info.randboss_fixture_projection_audit
    local total,calls={},{}
    local function move(nextGroup)
        local t=now()
        if group then total[group]=(total[group] or 0)+t-last end
        group,last=nextGroup,t
    end
    local function finish(prev,old_scope,...)
        proj_scope=old_scope
        move(prev)
        return ...
    end
    local function wrap(obj,key,kind)
        if type(obj)~="table" then return end
        local orig=obj[key]
        if type(orig)~="function" then return end
        obj[key]=function(...)
            if not group then return orig(...) end
            local prev=group
            local old_scope=proj_scope
            local name=root.."/"..kind
            if projection_audit then
                if kind=="projection" or kind=="targeting" then
                    if prev:find("/decision",1,true) or prev:find("/tactics",1,true) or prev:find("/candidates",1,true) then
                        proj_scope=kind.."_preview"
                    elseif not proj_scope then proj_scope=kind.."_actual" end
                    name=root.."/"..proj_scope
                elseif proj_scope then
                    name=root.."/"..proj_scope.."/"..kind
                end
            end
            if (kind=="shader" or kind=="image") and prev:find("/particle_",1,true) then
                name=root.."/particle_"..kind
            end
            move(name)
            calls[name]=(calls[name] or 0)+1
            return finish(prev,old_scope,orig(...))
        end
    end
    local function wraps(obj,names,kind)
        for key in names:gmatch("%S+") do wrap(obj,key,kind) end
    end
    local p={}
    local previous,peak={},{}
    function p:scope(owner,func,...)
        assert(not group)
        root=owner
        move(owner.."/other")
        local t=last
        local function result(...)
            move(nil)
            if mode=="focus" then
                local elapsed=last-t
                local slower=not peak[owner] or elapsed>peak[owner].ms
                if slower then peak[owner]={ms=elapsed,turn=game.turn,parts={}} end
                for key,value in pairs(total) do
                    if slower and value~=(previous[key] or 0) then
                        peak[owner].parts[key]=value-(previous[key] or 0)
                    end
                    previous[key]=value
                end
            end
            return ...
        end
        return result(func(...))
    end
    function p:snapshot()
        local t,c={},{}
        for k,v in pairs(total) do t[k]=v end
        for k,v in pairs(calls) do c[k]=v end
        return t,c
    end
    function p:report(round)
        for key,ms in pairs(total) do print("@@ARENA","COST",round,key,ms,calls[key] or 0) end
    end
    function p:peaks(start)
        for root,v in pairs(peak) do
            for key,ms in pairs(v.parts) do print("@@ARENA","PEAK",root,v.turn-start,v.ms,key,ms) end
        end
    end
    if mode=="plain" then return p end
    if mode=="profile_fixture" then wraps(_G,"print","debug_print") end
    local npc=require "mod.class.NPC"
    wraps(npc,"actBase act","upkeep")
    wraps(npc,"doFOV computeFOV","vision")
    wraps(npc,"canProject","targeting")
    wraps(npc,"project","projection")
    wraps(require("engine.Astar"),"calc","path")
    wraps(require("mod.class.combat.DamageCalculator"),"resolve","damage")
    wraps(npc,"doAI runAI","decision")
    if projection_audit then
        local target=require("engine.Target")
        wraps(target,"getType","target_type")
        wraps(core.fov,"collect_circle collect_beam_any_angle","native_clear_area")
        wraps(target.defaults,"block_path","block_path")
        wraps(target.defaults,"block_radius","block_radius")
        wraps(game.level.map,"checkEntity checkAllEntitiesCount","blocking_entity_check")
        wraps(game.level.map,"checkAllEntities","grid_checks")
        wraps(npc,"lineFOV hasLOS","line_of_sight")
    end
    if __module_extra_info.randboss_fixture_deep then
        wraps(npc,"seen_by","vision_seen_by")
        wraps(npc,"reactionToward","reaction")
        wraps(npc,"canSee canSeeNoCache","visibility")
        wraps(npc,"hasLOS lineFOV","line_of_sight")
        wraps(npc,"getTalentTarget getTalentRange getTalentRadius getTalentRequiresTarget preUseTalent","talent_queries")
        wraps(game.level.map,"checkAllEntities","grid_checks")
        wraps(require("engine.Target"),"getType","target_type")
        wraps(npc,"projectDoAct","projection_act")
    end
    wraps(npc,"aiTalentTactics aiTacticEffectValues","tactics")
    wraps(npc,"aiTalentTargets aiGetAvailableTalents aiPreUseTalent aiCheckSustainedTalent","candidates")
    wraps(npc,"moveDirection aiFindBestGrid aiFindSafeGrid","path")
    wraps(npc,"useTalent forceUseTalent","talents")
    wraps(npc,"attackTarget attackTargetWith","melee")
    wraps(npc,"takeHit","hit")
    wraps(npc,"setEffect removeEffect","conditions")
    wraps(npc,"move","move")
    wraps(npc,"die","death")
    wraps(require("mod.class.Projectile"),"act","projectile")
    wraps(game.level.map,"processEffects","ground")
    wraps(require("engine.Particles"),"loaded","particle_init")
    wraps(require("engine.Shader"),"init","shader")
    wraps(core.display,"loadImage","image")
    wraps(core.particles,"newEmitter","particle_native")
    wraps(game,"displayDelayedLogMessages displayDelayedLogDamage log logSeen logVisible logPlayer","log")
    wraps(game.uiset,"display","hud")
    wraps(game,"targetDisplayTooltip","tooltip")
    wraps(game.uiset,"displayGameLog displayChatLog","messages")
    wraps(game.uiset,"displayMinimap","minimap")
    wraps(game,"displayMap","map")
    wraps(game.level.map,"displayEffects calcEffectVisibility displayEmotes","overlay")
    wraps(game.level.map,"displayParticles","particle_draw")
    if mode=="focus" or mode=="profile_fixture" then
        local calc=require "mod.class.combat.DamageCalculator"
        wraps(calc,"offence","offence")
        wraps(calc,"mitigate","mitigate")
        wraps(require("mod.class.combat.AilmentSystem"),"onEffect finish afterHit apply addBuildup crossTier tick","ailments")
        wraps(game.flyers,"add display","flyers")
        wraps(npc,"on_set_temporary_effect on_temporary_effect_added on_temporary_effect_removed","condition_hooks")
        wraps(npc,"aiSeeTargetPos aiCanPass","ai_checks")
        wraps(npc,"aiFindTarget aiTargetSimple","find_target")
        wraps(game.level.map,"updateMap","map_update")
        wraps(game.level.map,"display","map_tiles")
        wraps(game.level.map,"removeParticleEmitters removeParticleEmitter addParticleEmitter","particle_lists")
        wraps(game.uiset.logdisplay,"display","log_layout")
    end
    return p
end
return setup
