-- Actions use the player's ordinary movement, talent, inventory and dialog APIs.
local V=require "mod.class.ai.View"
local T=require "mod.class.ai.Trace"
local Encounter=require "mod.class.ai.Encounter"
local Match=require "mod.class.ai.Conditions"
local Position=require "mod.class.ai.Position"
local P={}
local swapped
local function distance(a,b) return core.fov.distance(a.x,a.y,b.x,b.y) end
local function targetAt(p,x,y)
    local m=game.level.map
    assert(type(x)=="number" and type(y)=="number" and x%1==0 and y%1==0 and
        x>=0 and x<m.w and y>=0 and y<m.h and m.seens(x,y),"Choose a visible tile")
    local a=m(x,y,m.ACTOR)
    if a and (a==p or p:canSee(a)) then return a end
    return {x=x,y=y,__no_self=true}
end
local function cast(p,id,target,secondary)
    local t=p.talents_def[id]
    if not t or not p:knowTalent(id) or t.mode=="passive" or p:isTalentCoolingDown(t) then return false end
    if target and target~=p and not t.no_energy and t.range and type(t.range)=="number" and
       distance(p,target)>Encounter.reach(p,t) then return false end
    T.verb=id
    local before=T.actions
    if secondary then target={__ai_targets={target,secondary}} end
    local ok=p:useTalent(id,nil,nil,nil,target)
    return ok or T.actions>before or game:hasDialogUp() or game.target_mode
end
local function allocate(p,c)
    for _,k in ipairs(c.stats or {}) do assert(p.stats_def[k],"Unknown stat") end
    for _,tree in ipairs(c.trees or {}) do
        assert(p.talents_types[tree]~=nil and p.talents_types_def[tree],"Unavailable category")
    end
    for _,list in ipairs{c.talents or {},c.unlearn or {}} do
        for _,id in ipairs(list) do
            local t=p.talents_def[id]
            assert(t and t.type and p:knowTalentType(t.type[1]) and not t.hide and not t.uber,"Unavailable tree for "..id)
        end
    end
    p:playerLevelup()
    local dialog=game.dialogs[#game.dialogs]
    assert(dialog and dialog.learnTalent and dialog.incStat,"Cannot level here")
    for _,id in ipairs(c.unlearn or {}) do dialog:learnTalent(id,false) end
    for _,tree in ipairs(c.trees or {}) do
        dialog:learnType(tree,true)
        if game.dialogs[#game.dialogs]~=dialog then return end
    end
    for _,k in ipairs(c.stats or {}) do
        local s=p.stats_def[k]
        assert(s and s.id,"Unknown stat")
        dialog:incStat(s.id,1)
    end
    for _,id in ipairs(c.talents or {}) do
        local t=p.talents_def[id]
        assert(t and t.type and p:knowTalentType(t.type[1]) and not t.hide and not t.uber,"Unavailable talent tree")
        dialog:learnTalent(id,1)
    end
    if dialog:finish() then
        game:unregisterDialog(dialog)
        dialog:unload()
        core.ai.trace("profile",p)
    end
end
local function known(p,x,y)
    local m=game.level.map
    return x and y and x>=0 and x<m.w and y>=0 and y<m.h and (m.seens(x,y) or m.has_seens(x,y) or m.remembers(x,y))
end
function P.act(p,c)
    local k=c.verb
    T.verb=k
    local d=game.dialogs[#game.dialogs]
    if k=="keep" then
        assert(not d or d.__CLASSNAME=="mod.dialogs.ShowEquipInven","Close the active dialog")
        local item=assert(p.inven[p.INVEN_INVEN][c.index],"Invalid item")
        assert(item.__transmo and V.item(item).name==c.expect,"Verify the chest item before moving it")
        item.__transmo=false
        p:checkEncumbrance()
        core.ai.trace("keep",p,item)
    elseif d then
        assert(k=="key" or k=="choose" or k=="button","A dialog is active")
        if k=="button" then
            local w=assert(d.uis[c.index],"Unknown button").ui
            assert(w.__CLASSNAME=="engine.ui.Button" and w.fct,"Not a button")
            w.fct()
        elseif k=="choose" then
            local item=assert((d.list or d.c_list and d.c_list.list or {})[c.index],"Invalid choice")
            assert(d.use,"Use the dialog keyboard instead")
            d:use(item)
        else
            local key=c.key
            assert(({ACCEPT=true,EXIT=true,MOVE_UP=true,MOVE_DOWN=true,MOVE_LEFT=true,MOVE_RIGHT=true,
                MOVE_PAGEUP=true,MOVE_PAGEDOWN=true,YES=true,NO=true,TAB=true})[key],"Unsupported dialog key")
            if key=="ACCEPT" and d.focus_ui and d.focus_ui.ui and d.focus_ui.ui.fct then
                local w=d.focus_ui.ui
                w.fct(w.list and w.list[w.sel or 1])
            else d.key:triggerVirtual(key) end
        end
    elseif k=="store" then
        local inv=p:getInven("INVEN")
        local item=inv[c.index]
        assert(c.growth and V.storable(p,item) and V.itemRef(item)==c.ref and V.item(item).name==c.expect,
               "Stash item changed")
        local m,x,y=game.level.map,p.x,p.y
        assert(m.seens(x,y) and x==c.x and y==c.y,"Stash position changed")
        p:doDrop(inv,c.index)
        local i=1
        while m:getObject(x,y,i) and m:getObject(x,y,i)~=item do i=i+1 end
        assert(m:getObject(x,y,i)==item,"Stash not confirmed")
        item.__ai_stored_by=p.name
        core.ai.trace("store",p,item,x,y)
    elseif k=="transfer" then
        local g=game.party.m_list[c.member]
        local receive=c.receive==true
        assert(g and V.carrier(g) and V.clean(g:getName())==c.recipient,"Party member unavailable")
        local sender,receiver=receive and g or p,receive and p or g
        local inv=sender:getInven("INVEN")
        local item=inv[c.index]
        assert(c.growth and V.shareable(sender,item,true) and V.itemRef(item)==c.ref and V.item(item).name==c.expect,
            "Review the item before transfer")
        if receive then
            assert(not game.zone.wilderness and game.party:canControl(g) and p:getEncumbrance()>p:getMaxEncumbrance()
                and V.capacityFit(p,g,item),"Unsafe party fitting")
        else
            assert(g:getEncumbrance()+math.ceil(item.encumber or 0)<=g:getMaxEncumbrance(),"Party member overloaded")
        end
        local ownLoad,otherLoad=p:getEncumbrance(),g:getEncumbrance()
        local done=false
        local before,turn=T.actions,game.turn
        local playerEnergy,otherEnergy=p.energy.value,g.energy.value
        local function give()
            -- PartySendItem excludes the controlled character. Select the
            -- giver through the same party command as the original hotkey.
            if receive then
                assert(game.party:setPlayer(g) and game.player==g,"Cannot control carrier")
                assert(game.party:canControl(p),"Cannot return control")
            end
            assert(sender:getInven("INVEN")[c.index]==item and game.player==sender,"Inventory changed")
            local dialog=require("mod.dialogs.UseItemDialog").new(false,sender,item,c.index,sender.INVEN_INVEN,function() done=true end)
            local entry
            for _,e in ipairs(dialog.list) do if e.action=="transfer" then entry=e break end end
            assert(entry,"Party transfer unavailable")
            game:registerDialog(dialog)
            dialog:use(entry)
            local selector=game.dialogs[#game.dialogs]
            assert(selector and selector.__CLASSNAME=="mod.dialogs.PartySendItem" and inv[c.index]==item,"Transfer interrupted")
            for _,e in ipairs(selector.list) do if e.actor==receiver then selector:use(e) break end end
            if not done and game.dialogs[#game.dialogs]==selector then game:unregisterDialog(selector) end
            assert(done,"Party transfer refused")
        end
        local ok,err=pcall(give)
        if receive and game.player==g then assert(game.party:setPlayer(p),"Cannot return control") end
        assert(game.player==p and T.actions==before and game.turn==turn,"Party control or turn changed")
        assert(playerEnergy==p.energy.value and otherEnergy==g.energy.value,"Transfer changed actor energy")
        if not ok then error(err,0) end
        p:checkEncumbrance()
        g:checkEncumbrance()
        core.ai.trace("transfer",p,item,c.recipient,{receive=receive,from=ownLoad,to=p:getEncumbrance(),
            recipientFrom=otherLoad,recipientTo=g:getEncumbrance(),recipientMax=g:getMaxEncumbrance(),
            actions=T.actions-before,ticks=game.turn-turn,energy=p.energy.value-playerEnergy,otherEnergy=g.energy.value-otherEnergy})
    elseif k=="carve" then
        local inv=p:getInven("INVEN")
        local item=inv[c.index]
        assert(c.growth and V.carvable(p,item) and V.itemRef(item)==c.ref and V.item(item).name==c.expect,
            "Review the natural gem first")
        local amount=item:getNumber()
        assert(cast(p,p.T_CREATE_ALCHEMIST_GEMS,nil),"Gem carving unavailable")
        local selector=game.dialogs[#game.dialogs]
        assert(selector and selector.__CLASSNAME=="mod.dialogs.ShowEquipInven"
            and selector.inven_actor==p and inv[c.index]==item and selector.filter(item),"Carving interrupted")
        selector:use({object=item,inven=inv,item=c.index})
        for _,o in ipairs(inv) do assert(o~=item or o:getNumber()<amount,"Natural gem still present") end
        core.ai.trace("carve",p,item)
    elseif k=="extract" then
        local inv=p:getInven("INVEN")
        local item=inv[c.index]
        assert(c.growth and V.extractable(p,item) and V.itemRef(item)==c.ref and V.item(item).name==c.expect,
            "Review the metal item first")
        -- Let the original talent create its selection dialog and run its own
        -- action, including random gem generation, resource and turn costs.
        assert(cast(p,p.T_EXTRACT_GEMS,nil),"Extraction unavailable")
        local selector=game.dialogs[#game.dialogs]
        assert(selector and selector.__CLASSNAME=="mod.dialogs.ShowEquipInven"
            and selector.inven_actor==p and inv[c.index]==item and selector.filter(item),"Extraction interrupted")
        selector:use({object=item,inven=inv,item=c.index})
        for _,o in ipairs(inv) do assert(o~=item,"Equipment still present") end
        core.ai.trace("extract",p,item)
    elseif k=="retire" then
        local inv=p:getInven("INVEN")
        local item=inv[c.index]
        local worn=p:getInven(c.slot)
        assert(c.growth and swapped and item and swapped.old==item and swapped.slot==c.slot and
            worn and worn.worn and worn.max==1 and swapped.new==worn[1] and
            V.itemRef(worn[1])==c.replacement and V.itemRef(item)==c.ref and V.item(item).name==c.expect and
            V.retirable(p,item) and item.subtype==worn[1].subtype,"Replaced equipment changed")
        swapped=nil
        local load=p:getEncumbrance()
        local gold=p.money
        p:transmoInven(p.INVEN_INVEN,c.index,item)
        p:checkEncumbrance()
        for _,o in ipairs(inv) do assert(o~=item,"Replaced equipment still present") end
        core.ai.trace("recycle",p,item,{slot=c.slot,replacedBy=V.item(worn[1]).name,
            loadBefore=load,loadAfter=p:getEncumbrance(),gold=p.money-gold})
    elseif k=="recycle" then
        local inv=p:getInven("INVEN")
        assert(type(c.items)=="table" and #c.items>0 and #c.items<=32,"Select 1 to 32 ordinary items")
        local bag,seen={},{}
        for _,row in ipairs(c.items) do
            local item=inv[row.index]
            assert(V.recyclable(p,item) and not seen[item] and V.itemRef(item)==row.ref
                and V.item(item).name==row.expect,"Review the pack before recycling")
            bag[#bag+1]=item
            seen[item]=true
        end
        -- The original action sorts the pack after each item. Locate the
        -- same object again so no stale index can consume the next item.
        for _,item in ipairs(bag) do
            local index
            for i,o in ipairs(p:getInven("INVEN")) do if o==item then index=i break end end
            assert(index and V.recyclable(p,item),"Pack changed during recycling")
            local load,gold=p:getEncumbrance(),p.money
            p:transmoInven(p.INVEN_INVEN,index,item)
            core.ai.trace("recycle",p,item,{loadBefore=load,loadAfter=p:getEncumbrance(),gold=p.money-gold})
        end
        p:checkEncumbrance()
    elseif k=="break-ice" then
        -- Stock Actor:move attacks the ice while encased. Never send the
        -- next bump once the effect is gone, even at the same coordinates.
        local g=game.level.map
        assert(p:hasEffect(p.EFF_FROZEN) and p:attr("encased_in_ice")
            and not p:attr("confused") and not p:attr("sleep") and not p:attr("blind")
            and p.x==c.x and p.y==c.y and p.life>=p.max_life*math.max(.6,c.minLife or .6),
            "Ice escape interrupted")
        T.verb="break-ice"
        p:attackOrMoveDir(g:isBound(p.x,p.y+1) and 2 or 8)
    elseif k=="wait" then p:waitTurn()
    elseif k=="move" then
        assert(not p:hasEffect(p.EFF_FROZEN) and not p:attr("encased_in_ice"),"Frozen, movement cancelled")
        assert(c.dir and c.dir>=1 and c.dir<=9 and c.dir~=5 and c.dir%1==0,"Use keypad direction")
        p:attackOrMoveDir(c.dir)
    elseif k=="walk" then
        assert(not p:hasEffect(p.EFF_FROZEN) and not p:attr("encased_in_ice"),"Frozen, walk cancelled")
        assert(known(p,c.x,c.y),"Unknown destination")
        p:mouseMove(c.x,c.y)
    elseif k=="stairs" then game.key:triggerVirtual("CHANGE_LEVEL")
    elseif k=="pickup" then p:playerPickup()
    elseif k=="inscribe" then
        local bag=p:getInven("INVEN")
        local item=bag[c.index]
        assert(c.growth and not p.no_inventory_access and item and item.type=="scroll"
            and (item.subtype=="infusion" or item.subtype=="rune") and item:isIdentified() and not item.__transmo
            and V.itemRef(item)==c.ref and V.item(item).name==c.expect,"Review the inscription first")
        p:playerUseItem(item,c.index,bag)
    elseif k=="use" or k=="wear" or k=="takeoff" or k=="drop" then
        local bag=assert(p.inven[c.inven or p.INVEN_INVEN],"Invalid inventory")
        local item=assert(bag[c.index],"Invalid item")
        assert(not c.expect or V.item(item).name==c.expect,"Item changed. Inspect inventory again.")
        if c.growth then
            assert(k=="wear" and bag==p.inven[p.INVEN_INVEN] and V.itemRef(item)==c.ref and item:isIdentified(),
                   "Equipment changed. Review again.")
            local dst=p:getInven(item.slot)
            local i=c.position or 1
            assert(dst and dst.worn and ((dst.max==1 and i==1 and (dst[1] and V.itemRef(dst[1]) or 0)==c.replace)
                   or (item.slot=="FINGER" and dst.max>1 and #dst<dst.max and i==#dst+1 and c.replace==0)),
                   "Slot changed. Review again.")
        end
        assert(not p.no_inventory_access,"Inventory disabled")
        if k=="wear" then
            assert(not bag.worn and p:canWearObject(item),"Cannot wear")
            swapped=nil
            local dst=c.growth and p:getInven(item.slot)
            local old=dst and dst.max==1 and dst[1]
            p:doWear(bag,c.index,item,nil,c.growth and p["INVEN_"..item.slot] or nil)
            if old and dst[1]==item and old~=item then swapped={old=old,new=item,slot=item.slot} end
        elseif k=="takeoff" then assert(bag.worn,"Not worn") p:doTakeoff(bag,c.index,item)
        elseif k=="drop" then assert(not bag.worn,"Take off first") p:doDrop(bag,c.index)
        else p:playerUseItem(item,c.index,bag) end
    elseif k=="skill" then
        local target,secondary
        if c.targets then
            assert(type(c.targets)=="table" and #c.targets==2 and type(c.targets[1])=="table"
                and type(c.targets[2])=="table" and not c.self and not c.x and not c.y,
                "Specify exactly two visible targets")
            target=targetAt(p,c.targets[1].x,c.targets[1].y)
            secondary=targetAt(p,c.targets[2].x,c.targets[2].y)
        else target=c.self and p or c.x and targetAt(p,c.x,c.y) or nil end
        if c.skill=="T_HEADSHOT" and p:knowTalent("T_HEADSHOT") then
            assert(not secondary and V.headshotTarget(p,target),"Headshot needs an in-range marked target or active Concealment")
        end
        assert(cast(p,c.skill,target,secondary),"Skill failed or unavailable")
    elseif k=="level" then allocate(p,c)
    elseif k=="rest" then p:restInit(c.turns)
    elseif k=="explore" then game.key:triggerVirtual("RUN_AUTO")
    else error("Unknown action "..tostring(k)) end
end

local function tryAid(p,hp,threshold)
    if hp>threshold then return end
    for _,token in ipairs{"HEALING","REGENERATION","SHIELDING"} do
        for tid in pairs(p.talents) do
            if type(tid)=="string" and tid:find(token,1,true) and
                (tid:find("INFUSION") or tid:find("RUNE")) and cast(p,tid,p) then return true end
        end
    end
end
local function archer(p,target,n,c)
    local q=p.inven[p.INVEN_QUIVER]
    local ammo=q and q[1] and q[1].combat
    if not ammo then return false end
    if ammo.shots_left and ammo.shots_left<=0 then p:waitTurn() return true end
    local shoot=p.talents_def.T_SHOOT
    if not shoot or distance(p,target)>p:getTalentRange(shoot) then return false end
    if n>=2 and cast(p,"T_VOLLEY",target) then return true end
    if target:hasEffect(target.EFF_MARKED) and cast(p,"T_HEADSHOT",target) then return true end
    if distance(p,target)<=3 and cast(p,"T_PIN_DOWN",target) then return true end
    return cast(p,"T_SHOOT",target)
end

local function approach(p,target)
    if not Position.advance(p,target,1) then return "path-obstructed" end
end

-- When our last shot kills a caster, its spell may have landed during the
-- same action. Only exempt a single, fully explained hit in the public log.
-- An unknown source, multiple hits or missing messages still stop the batch.
local function lastExchange(p,s,damage)
    if not s.foe or not s.logAt then return false end
    local count=T.lineSeq-s.logAt
    if count<2 or count>#T.lines then return false end
    local name=V.clean(p.name):lower()
    local hit=" hits "..name.." for "
    local death=" killed "..s.foe.."!"
    local amount,killed
    for i=#T.lines-count+1,#T.lines do
        local line=T.lines[i]:lower()
        local _,last=line:find(hit,1,true)
        if last then
            local src=line:sub(1,#s.foe+2)
            if amount or (src~=s.foe.."'s" and line:find(s.foe..hit,1,true)~=1) then return false end
            amount=tonumber(line:sub(last+1):match("^(%d+) "))
            if not amount then return false end
        elseif line:sub(-#death)==death then killed=true end
    end
    return killed and amount and math.abs(damage-amount)<=0.501
end

-- A batch is a conditional plan. Re-evaluate at every input boundary.
function P.lifeLoss(s,p)
    -- Allocation can leave life temporarily above the new maximum.
    -- Exclude only the exact clamp. Retain the full delta below the cap.
    if s.health and s.cap==p.max_life and s.health>s.cap and p.life==s.cap then return 0 end
    return (s.health or p.life)-p.life
end
-- One recovery tick after a pickup, only if the last tick already gained
-- enough life to project crossing the normal equipment safety threshold.
local function readyAfterPickup(p,s)
    local at=s.picked
    if not at or T.actions~=at.action+1 or p.x~=at.x or p.y~=at.y or
       p.life<p.max_life*.8 or p.life>=p.max_life*.92 or p.life*2-at.life<p.max_life*.92 or
       not p:hasEffect(p.EFF_REGENERATION) or p.no_inventory_access or
       game.zone.no_autoexplore or game.level.no_autoexplore or p.never_move~=1 or
       p.air and (p.air_regen<0 or p.is_suffocating or p.force_suffocate) or
       Encounter.status(p) or #p:spotHostiles()>0 then return false end
    for id in pairs(p.tmp) do
        local def=p.tempeffect_def[id]
        if not def or def.status=="detrimental" and id~=p.EFF_INFUSION_COOLDOWN and id~=p.EFF_RUNE_COOLDOWN then
            return false
        end
    end
    return true
end
function P.decide(p,c,s)
    local hp=(p.life-p.die_at)/math.max(1,p.max_life-p.die_at)
    if hp<(c.danger or 0.45) then return "low-life" end
    if p.air and p.air<p.max_air*.92 and (p.air_regen<0 or p.is_suffocating or p.force_suffocate
        or p:hasEffect(p.EFF_SUFFOCATING)) then return "air" end
    if s.level~=game.level then return "zone-changed" end
    if p.encumbered then
        if c.task~="floor" or not readyAfterPickup(p,s) then return "encumbered" end
        s.picked=nil
        T.verb="recover-load"
        p:waitTurn()
        return
    end
    s.picked=nil
    if c.task=="sequence" then
        local action=c.steps[s.index]
        if not action then return "sequence-complete" end
        if (action.verb=="move" or action.verb=="walk") and (p:hasEffect(p.EFF_FROZEN) or p:attr("encased_in_ice")) then
            return "frozen"
        end
        s.index=s.index+1
        P.act(p,action)
        return
    end
    if c.task=="wait" then
        if c.stopEnemy and #p:spotHostiles()>0 then return "enemy" end
        T.verb="wait"
        p:waitTurn()
        return
    end
    if c.task=="rest" or c.task=="walk" then
        if s.started then return "arrived-or-interrupted" end
        s.started=true
        c.verb=c.task
        P.act(p,c)
        return
    end
    local enemies=p:spotHostiles()
    local projectile=false
    s.incoming=nil
    for i=#enemies,1,-1 do
        if enemies[i].projectile then
            local shot=table.remove(enemies,i)
            projectile=true
            if not s.incoming then s.incoming={} end
            s.incoming[#s.incoming+1]={x=shot.x,y=shot.y}
        end
    end
    local bossPlan=c.bossPlan or (c.plan and c.plan.scope~="normal" and c.plan)
    local damage=P.lifeLoss(s,p)
    s.health,s.cap=p.life,p.max_life
    local restricted=game.zone and game.zone.no_autoexplore or game.level and game.level.no_autoexplore
    local nav=restricted and c.task=="floor" and type(c.passages)=="table" and c.passages
    if nav and (type(nav.guides)~="table" or type(nav.wait)~="number" or type(nav.wall)~="string"
        or type(nav.tunnel)~="string" or nav.limit and type(nav.limit)~="number") then return "passage-config" end
    if nav then
        local m=game.level.map
        local g=m(p.x,p.y,m.TERRAIN)
        if g and V.clean(g.name):lower()==nav.tunnel then
            if projectile or damage>0 or Encounter.status(p) or p:attr("never_move")
                or p:attr("encased_in_ice") or m:getObject(p.x,p.y,1) then return "passage-risk" end
            if #enemies>0 then
                if hp<.92 or c.stopEnemy then return "passage-risk" end
                for _,v in ipairs(enemies) do
                    if not v.actor or (v.actor.rank or 1)>=4 then return "passage-risk" end
                end
                return require("mod.class.ai.Passage").evacuate(p,nav,s,enemies)
            end
            return require("mod.class.ai.Passage").advance(p,nav,s)
        end
    end
    if c.evadeShots and c.task=="fight" then
        if #enemies>0 then return "enemy" end
        if not projectile then return "clear" end
        if hp<.8 or Encounter.status(p) or p:attr("never_move") or p:attr("encased_in_ice") then return "projectile" end
        if c.plan and not s.checkedGuard then
            s.checkedGuard=true
            for _,rule in ipairs(c.plan.rules) do
                if rule.onProjectile and not rule.disabled then
                    if not Position.sidestep(p,s.incoming,enemies,true) then return "projectile" end
                    -- After casting, repeat the live missile, HP and tile checks
                    -- on the next decision. Never reuse a stale landing tile.
                    if Encounter.decide(p,c,s,nil,enemies,hp,cast,c.plan,damage,false,true) then return end
                    break
                end
            end
        end
        if not Position.sidestep(p,s.incoming,enemies) then return "projectile" end
        return
    end
    if #enemies==0 and Encounter.status(p) then
        local plan=s.bossStart and bossPlan or c.plan
        if plan then return Encounter.decide(p,c,s,nil,enemies,hp,cast,plan,damage) end
        return Encounter.status(p)
    end
    if #enemies==0 and damage>p.max_life*(c.unseenHit or .12) then
        if c.task~="floor" or c.unseenHit or hp<.72 or not lastExchange(p,s,damage) then return "unseen-hit" end
    end
    s.foe,s.logAt=nil,nil
    if #enemies>0 then
        s.pursuit=nil
        core.ai.swept=false
        local closest,rank,score=nil,0,math.huge
        for _,entry in ipairs(enemies) do
            local a=entry.actor
            local weight=distance(p,a)+a.life/math.max(1,a.max_life)*2
            if bossPlan and (a.rank or 1)>=4 then weight=weight-100 end
            if c.focus and c.focus~="" and (c.focus==entry.name or c.focus==a:getName()) then weight=weight-200 end
            if weight<score then closest,score=a,weight end
            rank=math.max(rank,a.rank or 1)
        end
        if rank>=4 and (c.boss==false or not (c.boss or bossPlan)) then return "boss" end
        if c.stopEnemy then return "enemy" end
        if c.task=="floor" then s.foe,s.logAt=V.clean(closest:getName()):lower(),T.lineSeq end
        if rank>=4 and not s.bossStart then s.bossStart=T.actions end
        if s.bossStart and c.bossSteps and T.actions-s.bossStart>=c.bossSteps then return "review" end
        local plan=c.plan
        if s.bossStart then plan=bossPlan end
        if plan then
            if not s.combat then s.combat=T.actions end
            local limit=rank>=3.2 and c.rareSteps or rank>=3 and c.eliteSteps
            if not s.bossStart and limit and T.actions-s.combat>=limit then return "review" end
            return Encounter.decide(p,c,s,closest,enemies,hp,cast,plan,damage)
        end
        if p:hasEffect(p.EFF_FROZEN) then return "frozen" end
        local signature=table.concat({p.x,p.y,closest.x,closest.y,closest.life,#enemies},",")
        s.repeats=signature==s.lastFight and s.repeats+1 or 0
        s.lastFight=signature
        if s.repeats>=8 then return "combat-loop" end
        if not s.combat then s.combat=T.actions end
        local budget
        if c.task=="floor" and c.bossPlan then
            if Encounter.stalled(s,closest,distance(p,closest),c.bossPlan.stall or 18) then return "combat-loop" end
            if rank>=3.2 then budget=c.rareSteps elseif rank>=3 then budget=c.eliteSteps end
        elseif not s.bossStart then
            budget=(rank>=3.2 and (c.rareSteps or 6)) or (rank>=3 and (c.eliteSteps or 18))
        end
        if budget and T.actions-s.combat>=budget then return "review" end
        if tryAid(p,hp,c.heal or 0.74) then return end
        if p:attr("blind") or p:attr("confused") then return "impaired" end
        for _,id in ipairs(c.priority or {}) do if cast(p,id,closest) then return end end
        if p:knowTalent("T_SHOOT") and archer(p,closest,#enemies,c) then return end
        if distance(p,closest)<=1 then
            T.verb="attack"
            p:move(closest.x,closest.y)
            return
        end
        if p:knowTalent("T_SHOOT") or c.melee then return approach(p,closest) end
        return "tactics"
    end
    if p:hasEffect(p.EFF_FROZEN) then return "frozen" end
    if projectile then return "projectile" end
    -- Round a corner toward a last seen tile. Never follow an actor reference
    -- through fog or attack an unseen occupant.
    local goal=s.pursuit
    if goal and goal.remaining>0 and damage<=0 and hp>=.72 and not game.level.map.seens(goal.x,goal.y) then
        goal.remaining=goal.remaining-1
        if Position.advance(p,goal,goal.range) then return end
    end
    if (c.task=="floor" or c.task=="explore") and hp<1 then
        local plan=s.fight and s.fight.plan or c.plan
        if plan then
            local healed=Encounter.decide(p,c,s,nil,enemies,hp,cast,plan,damage,true)
            if healed==true then return end
            if healed then return healed end
        end
    end
    s.combat,s.bossStart,s.progress,s.lastFight,s.fight,s.pursuit=nil,nil,nil,nil,nil,nil
    if c.task=="fight" then return "clear" end
    if game.zone.wilderness then return "overworld" end
    if restricted and not nav then return "no-autoexplore" end
    if c.task=="floor" and p:attr("never_move") then
        if hp<.72 or damage>0 or Encounter.status(p) or (s.immobile or 0)>=6 then return "impaired" end
        s.immobile=(s.immobile or 0)+1
        T.verb="recover"
        p:waitTurn()
        return
    end
    s.immobile=nil
    local m=game.level.map
    local pos=p.x+m.w*p.y
    local g=m(p.x,p.y,m.TERRAIN)
    if c.task~="floor" and (g.change_level or g.change_zone) and T.actions>s.start then
        if c.exit~=false or s.exit then return "exit" end
        s.exit=pos
    end
    if c.pickup~=false and not p.no_inventory_access and not s.loot[pos] and V.freshLoot(p,m,p.x,p.y) and
       (c.pickup==true or p:getEncumbrance()<p:getMaxEncumbrance()*0.78) then
        s.loot[pos]=true
        if c.task=="floor" and p.life<p.max_life*.92 then
            s.picked={action=T.actions,x=p.x,y=p.y,life=p.life}
        end
        T.verb="pickup"
        p:playerPickup()
        return
    end
    if not p.resting and s.rest~=pos and Match.shouldRest(p,c.plan) then
        s.rest=pos
        p:restInit()
        return
    end
    if nav then return require("mod.class.ai.Passage").advance(p,nav,s) end
    T.verb="explore"
    if c.task=="floor" and core.ai.swept then return "floor-clear" end
    -- Picking up an item and resting in place are not navigation attempts.
    s.visits[pos]=(s.visits[pos] or 0)+1
    if s.visits[pos]>3 then return "route-loop" end
    if not p:autoExplore() then
        if c.task=="floor" then return core.ai.swept and "floor-clear" or "path-obstructed" end
        return "explored"
    end
    while p:enoughEnergy() and p:runStep() do end
end
return P
