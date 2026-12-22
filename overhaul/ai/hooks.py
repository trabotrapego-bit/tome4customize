"""Small, exact-match patches to upstream 1.7.6. Fail closed on source drift."""


def install(edit, tome, engine):
    cls = tome / "class"
    # Explicit save measurements use the same clone, queue, compression,
    # validity checks, error handling and file replacement as stock.
    edit(engine / "SavefilePipe.lua",
         ('self.saving = true\n\tcollectgarbage("collect")',
          """self.saving = true
    local prof=core.ai and core.ai.measureSave
    if prof then prof.queue=core.ai.now()-prof.start end
    collectgarbage("collect")
    if prof then prof.collect=core.ai.now()-prof.start-prof.queue end"""),
         ('-- Wait for feedback\n\twhile next(waiton) do',
          """if prof then prof.encode=core.ai.now()-prof.start-prof.queue-prof.collect end
    -- Wait for feedback
    while next(waiton) do"""),
         ('self.waiton = nil\n\n\tif game.log',
          """self.waiton = nil
    if prof then
        prof.wall=core.ai.now()-prof.start
        prof.write=prof.wall-prof.queue-prof.collect-prof.encode
        prof.start=nil
        prof.objects=savefile_pipe.current_nb
        core.ai.lastSave,core.ai.measureSave=prof,nil
    end

    if game.log"""))
    edit(engine / "Savefile.lua",
         ('if self.coroutine then coroutine.yield() end\n\tend\n\treturn processed',
          """if self.coroutine and (not core.ai or not core.ai.measureSave
            or processed%core.ai.measureSave.block==0) then coroutine.yield() end
    end
    return processed"""),
         *((f'function _M:save{k}({k.lower()}, no_dialog)\n\tcollectgarbage("collect")',
            f'''function _M:save{k}({k.lower()}, no_dialog)
    local prof=core.ai and core.ai.measureSave
    if not prof or not prof.shared then
        local start=prof and core.ai.now()
        collectgarbage("collect")
        if prof then prof.extraGC=prof.extraGC+core.ai.now()-start end
    end''') for k in ("World","Game")))
    edit(cls / "interface/ActorInscriptions.lua",
         ("-- Hotkey\n\tif oldpos then",
          """if core.ai and core.ai.trace and src and src.obj and self==game.player then
        core.ai.trace("inscribe",self,src.obj,id,oldname,name)
    end
    -- Hotkey
    if oldpos then"""))
    edit(engine / "Level.lua")
    edit(engine / "interface/ActorTalents.lua",
         ("if force_target and not old_target then old_target = rawget(who, \"getTarget\"); new_target = function(a) return force_target.x, force_target.y, not force_target.__no_self and force_target end end",
          """if force_target and not old_target then
                old_target=rawget(who, "getTarget")
                local choices=core.ai and type(force_target)=="table" and rawget(force_target,"__ai_targets")
                if choices then
                    local i=0
                    new_target=function()
                        i=i+1
                        local next_target=choices[i]
                        if next_target then return next_target.x,next_target.y,not next_target.__no_self and next_target end
                    end
                else
                    new_target=function() return force_target.x,force_target.y,not force_target.__no_self and force_target end
                end
            end"""))
    # Stop only when upstream has exhausted reachable exploration targets.
    # Walking over an exit on the way to an object does not finish a floor.
    edit(cls / "interface/PlayerExplore.lua",
         ('-- ...or vault door\n\t\tif #choices == 0 then',
          '-- ...or vault door\n\t\tif #choices == 0 and not (core.ai and core.ai.deferVaults) then'),
         ('if self.running_prev and (self.running_prev.explore == "exit" or',
          'if not (core.ai and core.ai.sweep) and self.running_prev and (self.running_prev.explore == "exit" or'),
         ('-- if still no destination, then the accessible parts of the level are fully explored and we can go to the next level',
          '''if core.ai and core.ai.sweep and #choices == 0 then
            core.ai.swept=true
            return false
        end
        -- if still no destination, then the accessible parts of the level are fully explored and we can go to the next level'''),
         ('\n\tend\n\treturn false\nend\n\nfunction _M:checkAutoExplore()',
          '\n\telseif core.ai and core.ai.sweep then core.ai.swept=true\n\tend\n\treturn false\nend\n\nfunction _M:checkAutoExplore()'))
    edit(engine / "GameEnergyBased.lua",
         ("local arr = level.e_array", "local arr = level.e_array\n\tlocal profile = core.ai and core.ai.profile"),
         ("e:actBase(self)", """local at=profile and core.ai.now()
                    e:actBase(self)
                    if profile then
                        profile.base=profile.base+(core.ai.now()-at)
                        profile.nbase=profile.nbase+1
                    end"""),
         ("e:act(self)\n\t\t\tend\n--", """local at=profile and core.ai.now()
                e:act(self)
                if profile then
                    local key=(e==self.player and "player" or "other")
                    profile[key]=profile[key]+(core.ai.now()-at)
                    profile.nact=profile.nact+1
                end
            end
--"""))
    edit(engine / "interface/ActorProject.lua",
         ('self:check("on_projectile_fired", proj, typ, x, y, damtype, dam, particles)',
          '''if core.ai and core.ai.projectile and proj.project and proj.project.def then
        core.ai.projectile(proj)
    end
    self:check("on_projectile_fired", proj, typ, x, y, damtype, dam, particles)'''))
    edit(engine / "Projectile.lua",
         ("function _M:act()", """function _M:act()
    if core.ai and core.ai.projectile and self.project and self.project.def and not self.dead then
        core.ai.projectile(self)
    end"""))
    edit(tome / "data/damage_types.lua",
         ('print("[PROJECTOR] starting dam", type, dam)',
          'local ai_original = dam\n\t\tprint("[PROJECTOR] starting dam", type, dam)'),
         ('source_talent_mode=source_talent_mode, initial_dam=initial_dam}',
          'source_talent_mode=source_talent_mode, initial_dam=initial_dam, ai_raw=ai_original}'))
    birth = '''newBirthDescriptor{
    type = "permadeath", name = "Local Unlimited",
    desc = {_t"Local offline campaign. Infinite lives and full talent respec."},
    game_state = {force_town_respec = false},
    copy = {infinite_respec = 1, infinite_lifes = 1},
}
'''
    key = 'newBirthDescriptor{\n\ttype = "permadeath",\n\tname = "Adventure",'
    edit(tome / "data/birth/descriptors.lua", (key, birth + key))
    edit(tome / "data/birth/worlds.lua",
         ('permadeath = { Exploration = "never",', 'permadeath = { ["Local Unlimited"]="never", Exploration = "never",'))
    edit(cls / "Game.lua",
         ("if self.level.data.ambient_bg_sounds then self.state:playAmbientSounds",
          """if self.level.data.ambient_bg_sounds and
            (not driver or not driver.measuringSeed or (__module_extra_info and __module_extra_info.ai_test_ambient)) then self.state:playAmbientSounds"""),
         ("self:defaultSavedFields{difficulty=true,", "self:defaultSavedFields{__ai_serial=true,difficulty=true,"),
         ("self:registerDialog(birth)", "self:registerDialog(birth)\n\tif core.ai then core.ai.birth = birth end"),
         ("function _M:tick()", '''local driver = core.ai and require("mod.class.ai.Driver")
function _M:tick()
    if not driver or driver.inside then return self:stockTick() end
    return driver.tick(self)
end

function _M:stockTick()'''),
         ('if changed then self:updateFOV() end',
          'if changed and not (core.ai and core.ai.skipFov) then self:updateFOV() end'))
    edit(cls / "Player.lua",
         ("function _M:onWorldEncounter(target, x, y)", """function _M:onWorldEncounter(target, x, y)
    if core.ai and require("mod.class.ai.Patrol").contact(self,target,x,y) then return end
    return self:aiOriginalWorldEncounter(target,x,y)
end

function _M:aiOriginalWorldEncounter(target, x, y)"""),
         ("local function spotHostiles(self, actors_only)", """local function scanLayer(layer,x,y,w,h,r,opaque,apply)
    local map=game.level.map
    if not core.ai.fastRun or not core.fov.occupied then
        return core.fov.calc_circle(x,y,w,h,r,opaque,apply,nil)
    end
    local prof=core.ai.profile
    if prof and prof.verify then
        local expected={}
        core.fov.calc_circle(x,y,w,h,r,opaque,function(_,cx,cy)
            if map(cx,cy,layer) then expected[#expected+1]=cy*w+cx end
        end,nil)
        local i=0
        core.fov.occupied(x,y,w,h,r,opaque,function(_,cx,cy)
            i=i+1
            assert(expected[i]==cy*w+cx,"FOV order mismatch")
        end,map.map,map.TERRAIN,layer)
        assert(i==#expected,"FOV count mismatch")
        prof.checks=prof.checks+1
    end
    return core.fov.occupied(x,y,w,h,r,opaque,apply,map.map,map.TERRAIN,layer)
end

local function spotHostiles(self, actors_only)"""),
         ("""core.fov.calc_circle(self.x, self.y, game.level.map.w, game.level.map.h, self.sight or 10, function(_, x, y) return game.level.map:opaque(x, y) end, function(_, x, y)
		local actor =""","""scanLayer(game.level.map.ACTOR,self.x, self.y, game.level.map.w, game.level.map.h, self.sight or 10, function(_, x, y) return game.level.map:opaque(x, y) end, function(_, x, y)
		local actor ="""),
         ("""core.fov.calc_circle(self.x, self.y, game.level.map.w, game.level.map.h, self.sight or 10, function(_, x, y) return game.level.map:opaque(x, y) end, function(_, x, y)
			local proj =""","""scanLayer(game.level.map.PROJECTILE,self.x, self.y, game.level.map.w, game.level.map.h, self.sight or 10, function(_, x, y) return game.level.map:opaque(x, y) end, function(_, x, y)
			local proj ="""),
         ('game.level.map:particleEmitter(self.x, self.y, 1, "dust_trail")',
          'if not (core.ai and core.ai.fastRun) then game.level.map:particleEmitter(self.x, self.y, 1, "dust_trail") end'),
         ("function _M:useEnergy(val)", """function _M:useEnergy(val)
    if core.ai and core.ai.action and self == game.player then core.ai.action(self,val) end"""),
         ("function _M:on_pickup_object(o)", """function _M:on_pickup_object(o)
    if o and type(o)=="table" then o.__ai_stored_by=nil end
    if core.ai and core.ai.trace then core.ai.trace("pickup",self,o) end"""),
         ("function _M:runMoved()\n\tself:playerFOV()", """function _M:runMoved()
    if core.ai and core.ai.fastRun then game.level.map.clean_fov = true end
    self:playerFOV()"""))
    edit(cls / "Actor.lua",
         ("self.displacement_shield_target:takeHit(displaced, src)",
          """local flow=core.ai and core.ai.hit_flow
            if flow and flow.actor==self then
                flow.amount,flow.to,flow.src=displaced,self.displacement_shield_target,src
            end
            self.displacement_shield_target:takeHit(displaced, src)"""),
         ("mod.class.interface.ActorLife.die(self, src, death_note)", """mod.class.interface.ActorLife.die(self, src, death_note)
    if core.ai and core.ai.trace then core.ai.trace("death", self,src,death_note) end"""),
         ("function _M:postUseTalent(ab, ret, silent)\n\tif not ret then return end",
          """function _M:postUseTalent(ab, ret, silent)
    if not ret then return end
    if core.ai and core.ai.castReceipt and self==game.player and ab.id==core.ai.castReceipt.skill then
        core.ai.castReceipt.confirmed=true
    end
    if core.ai and core.ai.trace then core.ai.trace("skill",self,ab) end"""),
         ("function _M:onWear(o, inven_id, bypass_set, silent)", """function _M:onWear(o, inven_id, bypass_set, silent)
    if core.ai and core.ai.trace then core.ai.trace("wear",self,o,inven_id) end"""),
         ("function _M:onTakeoff(o, inven_id, bypass_set, silent)", """function _M:onTakeoff(o, inven_id, bypass_set, silent)
    if core.ai and core.ai.trace then core.ai.trace("takeoff",self,o,inven_id) end"""),
         ("function _M:levelup()", """function _M:levelup()
    if core.ai and core.ai.trace then core.ai.trace("level",self) end"""),
         ("function _M:actBase()", """function _M:actBase()
    if core.ai and core.ai.sample then core.ai.sample(self) end"""))
    edit(engine / "interface/ActorFOV.lua",
         ("core.fov.calc_default_fov(", """local calc=core.fov.calc_default_fov
        if core.ai and core.ai.fastRun and __module_extra_info and __module_extra_info.ai_test_vision=="fast" then
            calc=assert(core.fov.ai_default_fov)
            local prof=core.ai.profile
            if prof then prof.fastSight=(prof.fastSight or 0)+1 end
        end
        calc("""))
    edit(cls / "NPC.lua",
         ("self:doFOV()", """local prof=core.ai and core.ai.profile
        local at=prof and core.ai.now()
        self:doFOV()
        if prof then prof.npcVision=prof.npcVision+(core.ai.now()-at) end"""),
         ("self:doAI()", """at=prof and core.ai.now()
        self:doAI()
        if prof then prof.npcAI=prof.npcAI+(core.ai.now()-at) end"""),
         ("return mod.class.Actor.addedToLevel(self, level, x, y)", """if core.ai and core.ai.trace then core.ai.trace("spawn",self,x,y) end
    return mod.class.Actor.addedToLevel(self, level, x, y)"""))
    edit(cls / "interface/ActorLife.lua",
         ("if self.onTakeHit then value = self:onTakeHit(value, src, death_note) end",
          """local incoming, barrier = value, self.damage_shield_absorb or 0
    local parent, flow = core.ai and core.ai.hit_flow
    if core.ai and core.ai.trace and (parent or self.displacement_shield) then
        flow={actor=self}
        if parent and parent.to==self and parent.src==src and not parent.claimed then
            flow.from=parent
            parent.claimed=true
        end
        core.ai.hit_flow=flow
    end
    if self.onTakeHit then value = self:onTakeHit(value, src, death_note) end
    if flow then core.ai.hit_flow=parent end
    if core.ai and core.ai.trace then
        local applied = death_note and death_note.cant_die and value >= self.life and self.life-1 or value
        core.ai.trace("damage",self,src,death_note,incoming,math.max(0,applied),barrier,flow)
    end"""))
    edit(engine / "interface/ActorLife.lua",
         ("self.life = util.bound(self.life + value, self.die_at, self.max_life)",
          """local previous = self.life
    self.life = util.bound(self.life + value, self.die_at, self.max_life)
    if core.ai and core.ai.trace then core.ai.trace("heal",self,src,self.life-previous,value) end"""))
    edit(cls / "interface/Archery.lua",
         ("if crit then self:logCombat(target, \"#{bold}##Source# performs a ranged",
          """if core.ai and core.ai.trace then core.ai.trace("shot",target,self,talent,true,crit) end
        if crit then self:logCombat(target, "#{bold}##Source# performs a ranged"""),
         ("if talent.archery_onmiss then", """if core.ai and core.ai.trace then core.ai.trace("shot",target,self,talent,false,false) end
        if talent.archery_onmiss then"""))
    edit(cls / "interface/Combat.lua",
         ('if hitted then game.level.map:particleEmitter(target.x, target.y, 1, "melee_attack",',
          '''if core.ai and core.ai.trace then core.ai.trace("melee",target,self,nil,hitted,crit) end
    if hitted then game.level.map:particleEmitter(target.x, target.y, 1, "melee_attack",'''))
    edit(engine / "Map.lua",
         ("for i = 0, self.w * self.h - 1 do self.seens[i] = nil self.infovs[i] = nil end",
          """if core.ai and core.ai.fastRun then
        -- The two tables only contain numeric grid indices. Preserve their
        -- identity and call metatables, including index zero.
        for i in pairs(self.seens) do self.seens[i]=nil end
        for i in pairs(self.infovs) do self.infovs[i]=nil end
    else
        for i = 0, self.w * self.h - 1 do self.seens[i] = nil self.infovs[i] = nil end
    end"""),
         ("function _M:addObject(x, y, o)", """function _M:addObject(x, y, o)
    if core.ai and core.ai.trace then core.ai.trace("drop",nil,o,x,y,self) end"""))
    edit(engine / "Entity.lua",
         ("function _M:cloned(src)", "function _M:cloned(src)\n    self.__ai_key=nil"))
    edit(engine / "LogDisplay.lua",
         ('print("[LOG]", str)', '''if core.ai and core.ai.log then core.ai.log(str) else print("[LOG]", str) end'''))
    edit(engine / "interface/ActorTemporaryEffects.lua",
         ("self.tmp[eff_id] = p\n", """self.tmp[eff_id] = p
    if core.ai and core.ai.trace then core.ai.trace("effect+",self,eff_id,p) end
"""),
         ("self.tmp[eff] = nil", """self.tmp[eff] = nil
    if core.ai and core.ai.trace then core.ai.trace("effect-",self,eff,p) end"""))
    edit(tome / "data/quests/high-peak.lua",
         ("p.winner = how", """p.winner = how
    if core.ai and core.ai.trace then core.ai.trace("winner",p,how) end"""))

