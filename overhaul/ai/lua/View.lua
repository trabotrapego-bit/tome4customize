-- Only player-facing information crosses the command channel. Full actors,
-- engine uids and unrevealed equipment belong to the research stream.
local M = {}
function M.clean(x)
    local s=tostring(x or ""):gsub("#UID:%d+:%d+#",""):gsub("#[%w_{} ,%.%-]+#","")
    return (s:gsub("%$[^%$]+%$",""))
end
function M.fields(t)
    local r={}
    for k,v in pairs(t or {}) do
        if type(v)=="number" or type(v)=="boolean" or type(v)=="string" then r[tostring(k)]=v end
    end
    return r
end
local function get(a,k,...)
    if not a[k] then return end
    local ok,v=pcall(a[k],a,...)
    if ok and (type(v)=="number" or type(v)=="string") then return v end
end
function M.item(o,private)
    local known=private or (o.isIdentified and o:isIdentified())
    local r={name=M.clean(private and o.name or get(o,"getName",{do_color=false}) or "item"),
        type=o.type,subtype=o.subtype,known=not not known}
    r.chest=not not o.__transmo
    if known then
        r.tier=o.material_level
        r.quality=o.unique and "unique" or o.randart and "randart" or o.rare and "rare" or o.egoed and "ego" or "normal"
        r.combat=M.fields(o.combat)
        r.bonuses=M.fields(o.wielder)
        if o.wielder and type(o.wielder.can_breath)=="table" then r.breath=M.fields(o.wielder.can_breath) end
        r.stats=M.fields(o.wielder and o.wielder.inc_stats)
        r.damage=M.fields(o.wielder and o.wielder.inc_damage)
        r.resists=M.fields(o.wielder and o.wielder.resists)
        r.slot=o.slot
        r.power=o.power
        r.cost=o.cost
        r.affixes={}
        for _,pair in ipairs(o.ego_list or {}) do
            local e=pair[1]
            if e then r.affixes[#r.affixes+1]=M.clean(type(e)=="table" and (e.name or e.define_as) or e) end
        end
    end
    return r
end
-- Session-local handles for public inventory only. Stock doWear sorts bags.
local refs=setmetatable({},{__mode="k"})
local serial=0
local groups={inc_stats=true,inc_damage=true,resists=true,talents_types_mastery=true}
function M.itemRef(o)
    if not refs[o] then serial=serial+1 refs[o]=serial end
    return refs[o]
end
local function ordinary(p,o,voluntary,replaced)
    return not not (o and not o.__transmo and not p.no_inventory_access
        and o:isIdentified() and (o.type=="weapon" or o.type=="armor" or
            (replaced and o.type=="ammo" and o.slot=="QUIVER" and not o.egoed
             and (o.subtype=="arrow" or o.subtype=="shot")))
        and not (o.__tagged or o.unique or o.randart or o.rare or o.cursed or o.tinker or o.tinkered
            or o.set_list or o.use_power or o.use_talent or (o.no_drop and not voluntary) or o.quest or o.plot))
end
function M.recyclable(p,o)
    return not not (ordinary(p,o) and p:attr("has_transmo") and p:transmoFilter(o))
end
-- no_drop controls death drops. UseItemDialog's voluntary "transmo now"
-- action checks bag, tag, chest and transmoFilter including no_transmo.
function M.retirable(p,o)
    return not not (ordinary(p,o,true,true) and o:getNumber()==1 and p:attr("has_transmo") and p:transmoFilter(o))
end
-- A local, in-world stash for characters without the transmutation chest.
-- Mark just the physical object. Nearby loot and identical copies are new.
function M.storable(p,o)
    if not ordinary(p,o,true) or p:attr("has_transmo") or not game.zone or game.zone.wilderness or o.egoed or o.on_drop
       or o.auto_pickup or o:getNumber()~=1 or (o.encumber or 0)<=0 or not p.x then return false end
    local m=game.level.map
    return not m.attrs(p.x,p.y,"on_drop") and not game.zone.no_autoexplore and not game.level.no_autoexplore
end
function M.freshLoot(p,m,x,y)
    local i=1
    while true do
        local o=m:getObject(x,y,i)
        if not o or o.__ai_stored_by~=p.name then return o end
        i=i+1
    end
end
function M.carrier(g)
    local member=game.party and game.party:hasMember(g)
    return member and member.control=="full" and g~=game.player and not g.dead and not g.no_inventory_access
        and g:getInven(g.INVEN_INVEN) and g:canAddToInven(g.INVEN_INVEN)
        and not (g:attr("sleep") and not g:attr("lucid_dreamer")) and game.level:hasEntity(g)
end
function M.shareable(p,o,reserve)
    -- UseItemDialog allows a voluntary transfer even when a death drop is
    -- disabled. Keep tagged, special, stacked and chest items protected.
    return ordinary(p,o,reserve,reserve) and not o.__transmo_pre and o:getNumber()==1
       and game.party and game.party:countInventoryAble()>=2
end
function M.capacityFit(p,g,o)
    if not o or not o.wielder or (o.wielder.max_encumber or 0)<=0
       or not M.shareable(g,o,true) or not p:canAddToInven(p.INVEN_INVEN)
       or g.no_leave_control or p.no_inventory_access
       or not (o.slot=="BELT" or o.slot=="FEET" or o.slot=="CLOAK" or o.slot=="HANDS" or o.slot=="HEAD")
       or o.type~="armor" or not p:canWearObject(o,o.slot) then return end
    local dest=p:getInven(o.slot)
    if not dest or not dest.worn or dest.max~=1 or #dest~=0 then return end
    for key,v in pairs(o.wielder) do
        if type(v)~="number" and (type(v)~="table" or next(v)) then return end
        if type(v)=="number" and ((key=="fatigue" and v>0) or (key~="fatigue" and v<0)) then return end
    end
    local fit=require("mod.class.ai.Fitting").emptySlot(p,o)
    if not fit or not fit.maxLoad then return end
    local load=p:getEncumbrance()+math.ceil(o.encumber or 0)
    if fit.maxLoad<load or fit.maxLoad<=p:getMaxEncumbrance()+math.ceil(o.encumber or 0) then return end
    return {ref=M.itemRef(o),name=M.item(o).name,slot=o.slot,loadCeiling=load,maxLoad=fit.maxLoad,changes=fit.changes}
end
function M.extractable(p,o)
    return ordinary(p,o) and p:knowTalent(p.T_EXTRACT_GEMS)
        and p:callTalent(p.T_EXTRACT_GEMS,"filterGem",o)
end
function M.carvable(p,o)
    return o and o.type=="gem" and o:isIdentified() and p:knowTalent(p.T_CREATE_ALCHEMIST_GEMS)
        and not (p.no_inventory_access or o.__transmo or o.__tagged or o.unique or o.randart or o.rare
            or o.egoed or o.cursed or o.no_drop or o.quest or o.plot or o.set_list or o.use_power or o.use_talent)
end
local function itemWeight(o)
    local weight=0
    o:forAllStack(function(part) weight=weight+(part.encumber or 0) end)
    return weight
end
function M.gear(p,private,growth)
    local out={}
    for slot,bag in pairs(p.inven or {}) do
        if type(slot)=="number" and type(bag)=="table" then
            for i,o in ipairs(bag) do
                local r=M.item(o,private)
                r.inven=slot
                r.index=i
                r.worn=not not bag.worn
                r.location=bag.name
                if not private and p==game.player then
                    r.weight=itemWeight(o)
                    r.counted=not (o.__transmo or o.__transmo_pre)
                    if growth and bag.worn then r.canRetire=M.retirable(p,o) end
                end
                if not private and p==game.player and slot==p.INVEN_INVEN then
                    if M.recyclable(p,o) then r.recycle=M.itemRef(o) end
                    if growth and M.retirable(p,o) then r.retire=M.itemRef(o) end
                    if not r.recycle and M.storable(p,o) then r.store=M.itemRef(o) end
                    if M.extractable(p,o) then r.extract=M.itemRef(o) end
                    if M.shareable(p,o) then r.share=M.itemRef(o)
                    elseif M.shareable(p,o,true) then r.reserveShare=M.itemRef(o) end
                    if M.carvable(p,o) then r.carve=M.itemRef(o) end
                    if o.alchemist_power or r.carve then r.count=get(o,"getNumber") or 1 end
                    if o.alchemist_power and r.known then r.ammoGem=true end
                end
                if growth and not private and p==game.player then
                    r.ref=M.itemRef(o)
                    if r.known and type(r.slot)=="string" then
                        local dst=p:getInven(r.slot)
                        r.capacity=dst and dst.max or 0
                        r.special=not not (o.tinker or o.tinkered or o.set_list or o.use_power or o.use_talent
                            or o.quest or o.plot or o.cursed or o.__tagged)
                        r.mastery=M.fields(o.wielder and o.wielder.talents_types_mastery)
                        for key,v in pairs(o.wielder or {}) do
                            if type(v)~="number" and not groups[key] and (type(v)~="table" or next(v)) then
                                r.special=true
                            end
                        end
                        if slot==p.INVEN_INVEN then
                            local ok,why=p:canWearObject(o,r.slot)
                            r.wearable=not not (ok and dst and dst.worn)
                            if not ok then r.blocked=M.clean(why) end
                        end
                    end
                end
                out[#out+1]=r
            end
        end
    end
    return out
end
function M.effects(p)
    local out={}
    for id,e in pairs(p.tmp or {}) do
        local def=p.tempeffect_def[id]
        if def then out[tostring(id)]={name=M.clean(def.desc or def.name),turns=e.dur,status=def.status} end
    end
    return out
end
-- Use the original preview multipliers. Only numeric costs and the pure
-- Mobility exhaustion formula. Never run an action or a pre-use hook.
function M.fixedCosts(p,t)
    if t.mode~="activated" or p:attr("force_talent_ignore_ressources") or
        p.talent_no_resources and p.talent_no_resources[t.id] then return end
    local costs,short
    for _,name in ipairs({"stamina","mana"}) do
        local base=t[name]
        if name=="stamina" and type(base)=="function" and type(t.base_stamina)=="number"
            and t.type and t.type[1]=="technique/mobility" then base=base(p,t) end
        local def=p.resources_def and p.resources_def[name]
        if type(base)=="number" and base>0 and def and (not def.talent or p.talents[def.talent]) then
            local factor=def.cost_factor
            if type(factor)=="function" then factor=factor(p,t,true,base) end
            local cost=p:alterTalentCost(t,name,base*(factor or 1))
            local min=p[def.getMinFunction](p)
            costs=costs or {}
            costs[name]=cost
            if min and p[def.getFunction](p)-cost<min then short=name end
        end
    end
    return costs,short
end
function M.skills(p,private)
    local out={}
    for id,n in pairs(p.talents or {}) do
        local t=p.talents_def[id]
        if t and (private or not t.hide or id=="T_SHOOT") then
            out[#out+1]={id=id,name=M.clean(t.name),mode=t.mode,rank=n,category=t.type and t.type[1],
                cooldown=p.talents_cd and p.talents_cd[id] or 0,active=not not (p.sustain_talents and p.sustain_talents[id])}
            if not private and p==game.player then
                local row=out[#out]
                row.costs,row.short=M.fixedCosts(p,t)
                row.instant=t.no_energy==true
                if id=="T_DISENGAGE" and t.getDist then row.jumpDistance=t.getDist(p,t) end
                if id=="T_TUMBLE" and p:hasHeavyArmor() then row.blocked="heavy-armour" end
            end
            if not private and p==game.player and t.short_info and p.inscriptions_data
                and p.inscriptions_data[t.short_name] then
                out[#out].inscription=M.clean(get(p,"callTalent",id,"short_info"))
            end
        end
    end
    table.sort(out,function(x,y) return tostring(x.id)<tostring(y.id) end)
    return out
end
function M.unit(p)
    return {name=M.clean(p.name),type=p.type,subtype=p.subtype,level=p.level,rank=p.rank,
        hp=p.life,maxhp=p.max_life,x=p.x,y=p.y}
end
function M.profile(p,detail,private,growth)
    local r=M.unit(p)
    r.shield=p.damage_shield_absorb or 0
    r.dieAt=p.die_at or 0
    r.speed=p.global_speed
    r.xp=p.exp
    r.nextXP=get(p,"getExpChart",p.level+1)
    r.gold=p.money
    if not private then
        r.load=get(p,"getEncumbrance")
        r.maxLoad=get(p,"getMaxEncumbrance")
        if detail and p==game.player then
            r.inscriptionSlots=p.max_inscriptions
            r.addedSlots=p.inscriptions_slots_added
        end
    end
    r.statPoints=p.unused_stats
    r.classPoints=p.unused_talents
    r.genericPoints=p.unused_generics
    r.categoryPoints=p.unused_talents_types
    r.resources={}
    for _,res in ipairs(p.resources_def or {}) do
        if not res.talent or p.talents[res.talent] then
            local k=res.short_name
            r.resources[k]={current=p[k],max=p[res.maxname],regen=p[res.regen_prop]}
        end
    end
    if p==game.player and p.x and game.level and game.level.map and not private then
        local m=game.level.map
        local g=m:isBound(p.x,p.y) and m(p.x,p.y,m.TERRAIN)
        r.ground=g and M.clean(g.name) or nil
    end
    if p==game.player and r.resources.air and not private then
        local air=r.resources.air
        air.noBreath=not not p:attr("no_breath")
        air.water=air.noBreath or (p.can_breath and p.can_breath.water or 0)>0
        air.suffocating=not not (p.is_suffocating and not air.noBreath)
        if p.x and game.level and game.level.map then
            local m=game.level.map
            local g=m(p.x,p.y,m.TERRAIN)
            if g and type(g.air_level)=="number" and not air.noBreath then
                local key=g.air_condition
                if not key or (p.can_breath and p.can_breath[key] or 0)<=0 then
                    air.terrain=g.air_level
                end
            end
        end
    end
    local quiver=p.inven and p.inven[p.INVEN_QUIVER]
    local ammo=quiver and quiver[1] and quiver[1].combat
    if quiver and quiver[1] and quiver[1].alchemist_power then
        r.resources.gems={current=quiver[1]:getNumber()}
    elseif ammo and ammo.shots_left then r.resources.ammo={current=ammo.shots_left,max=ammo.capacity} end
    if not private and p.alchemy_golem and p:knowTalent(p.T_REFIT_GOLEM) then
        local g=p.alchemy_golem
        r.golem={dead=not not g.dead,hp=g.life,maxhp=g.max_life}
    end
    r.descriptor=M.fields(p.descriptor)
    r.effects=M.effects(p)
    if p==game.player and not private and game:hasDialogUp() then
        for id in pairs(p.tmp or {}) do
            local def=p.tempeffect_def[id]
            if def and def.zone_wide_effect and def.no_remove and def.decrease==0 then
                r.zoneEffects=r.zoneEffects or {}
                r.zoneEffects[tostring(id)]=true
            end
        end
    end
    if not private and detail and game.party and p==game.player then
        r.carriers={}
        for i,g in ipairs(game.party.m_list) do
            if M.carrier(g) then
                local record={index=i,name=M.clean(g:getName()),load=g:getEncumbrance(),maxLoad=g:getMaxEncumbrance(),pack={}}
                if growth and p:getEncumbrance()>p:getMaxEncumbrance() then
                    record.canControl=not game.zone.wilderness and not not game.party:canControl(g)
                    record.ready=not not g:enoughEnergy()
                end
                for j,o in ipairs(g:getInven(g.INVEN_INVEN)) do
                    record.pack[#record.pack+1]=M.item(o).name
                    if growth and p:getEncumbrance()>p:getMaxEncumbrance() then
                        local fit=M.capacityFit(p,g,o)
                        if fit then
                            fit.index=j
                            record.capacityGear=record.capacityGear or {}
                            record.capacityGear[#record.capacityGear+1]=fit
                        end
                    end
                end
                r.carriers[#r.carriers+1]=record
            end
        end
    end
    if detail then
        r.stats={}
        for _,k in ipairs{"str","dex","con","mag","wil","cun","lck"} do r.stats[k]=get(p,"getStat",k) end
        r.defense=get(p,"combatDefense")
        r.armor=get(p,"combatArmor")
        r.attack=get(p,"combatAttack")
        r.physical=get(p,"combatPhysicalpower")
        r.spell=get(p,"combatSpellpower")
        r.mind=get(p,"combatMindpower")
        r.resists=M.fields(p.resists)
        r.skills=M.skills(p,private)
        if not private then
            r.trees={}
            if growth then r.generic={} r.learnable={} end
            for k,v in pairs(p.talents_types or {}) do
                local def=p.talents_types_def[k]
                if def and not def.hide then
                    local tree={known=v,mastery=p:getTalentTypeMastery(k),talents={}}
                    for _,t in ipairs(def.talents or {}) do
                        if type(t)=="table" and not t.hide then
                            tree.talents[#tree.talents+1]=t.id
                            if growth then
                                if t.generic then r.generic[t.id]=true end
                                local points=t.generic and p.unused_generics or p.unused_talents
                                if v and points>0 and not t.uber and p:getTalentLevelRaw(t)<(t.points or 1) then
                                    local ok,can=pcall(p.canLearnTalent,p,t)
                                    if ok and can then r.learnable[t.id]=true end
                                end
                            end
                        end
                    end
                    r.trees[k]=tree
                end
            end
        end
        r.gear=M.gear(p,private,growth)
        if not private and p==game.player then
            local w={worn=0,swap=0,pack=0,chest=0}
            for _,o in ipairs(r.gear) do
                local key=not o.counted and "chest" or o.worn and "worn" or
                    (o.location or ""):match("^QS_") and "swap" or "pack"
                w[key]=w[key]+o.weight
            end
            r.loadDetail=w
            if growth then
                r.capacityBonus=p.max_encumber or 0
                r.minStr=p.stats_def.str.min
                r.rawStr=p:getStat("str",nil,nil,true)+(p.inc_stats[p.STAT_STR] or 0)
            end
        end
    end
    return r
end

function M.headshotTarget(p,a)
    return a and a~=p and a.hasEffect and
        (a:hasEffect("EFF_MARKED") or p:isTalentActive("T_CONCEALMENT")) and
        core.fov.distance(p.x,p.y,a.x,a.y)<=p:getTalentRange(p.talents_def.T_HEADSHOT) or false
end

function M.visible(p)
    local map=game.level.map
    local list={}
    -- Only coordinates that the actual player FOV has revealed.
    local radius=math.floor(math.max(p.sight or 10,p.esp_range or 0,p.detect_range or 0,p.infravision or 0))
    for x=math.max(0,p.x-radius),math.min(map.w-1,p.x+radius) do
        for y=math.max(0,p.y-radius),math.min(map.h-1,p.y+radius) do
            if map.seens(x,y) then
                local a=map(x,y,map.ACTOR)
                if a and a~=p and p:canSee(a) then
                    local r=M.unit(a)
                    r.name=M.clean(get(a,"getName") or a.name)
                    r.hostile=p:reactionToward(a)<0
                    if r.hostile and p:knowTalent("T_HEADSHOT") then
                        r.headshot=M.headshotTarget(p,a)
                    end
                    if game.zone.wilderness and require("mod.class.ai.Patrol").isPatrol(a) then r.patrol=true end
                    if not r.hostile and a.summoner==p then r.summoned=true end
                    -- These three fields are on the visible effect tooltip.
                    local ds=a:hasEffect("EFF_DISPLACEMENT_SHIELD")
                    if ds then
                        r.displacement={turns=ds.dur,chance=ds.chance,absorbs=a.displacement_shield,
                            target=ds.target and M.clean(ds.target:getName()) or "unknown"}
                    end
                    list[#list+1]=r
                end
            end
        end
    end
    return list
end

function M.dialog()
    local d=game.dialogs[#game.dialogs]
    if not d then return end
    local r={kind=d.__CLASSNAME,title=M.clean(d.title),choices={},buttons={}}
    if d.ai_patrol then r.patrol=d.ai_patrol end
    if d.quest then r.quest=M.clean(d.quest.name) end
    if d.chat then r.text=M.clean(d.text) r.speaker=M.clean(d.npc and d.npc.name) end
    for i,ui in ipairs(d.uis or {}) do
        local w=ui.ui
        if w and w.__CLASSNAME=="engine.ui.Button" and w.fct then
            r.buttons[#r.buttons+1]={index=i,text=M.clean(w.text)}
        elseif w and w.__CLASSNAME=="engine.ui.Textzone" and not r.text then r.text=M.clean(w.text) end
    end
    local l=d.list or (d.c_list and d.c_list.list) or d.answers
    if type(l)=="table" then
        for i,item in ipairs(l) do
            local text=type(item)=="table" and (item.name or item.text or item[1]) or item
            if type(text)=="string" or type(text)=="table" then
                r.choices[#r.choices+1]={index=i,text=M.clean(text)}
            end
        end
    end
    return r
end

function M.terrain(p)
    local map=game.level.map
    local rows,points,known={},{},0
    local waterOnly=true
    for y=0,map.h-1 do
        local row={}
        for x=0,map.w-1 do
            local c=" "
            if not map.seens(x,y) and (game.zone.no_autoexplore or game.level.no_autoexplore) then
                -- A remembered opening may already have closed. Do not query its live terrain.
                if map.remembers(x,y) or map.has_seens(x,y) then c="?" known=known+1 end
            elseif map.seens(x,y) or map.remembers(x,y) or map.has_seens(x,y) then
                local g=map(x,y,map.TERRAIN)
                if g then
                    known=known+1
                    c=g.door_opened and "+" or g.does_block_move and "#" or "."
                    if c=="." and M.clean(g.name):lower()=="unstable sand tunnel" then c="^" end
                    if c=="." and type(g.air_level)=="number" and g.air_level<0 then
                        c="~"
                        if g.air_condition~="water" then waterOnly=false end
                    end
                    if g.change_level or g.change_zone or g.special or g.notice then
                        c=g.change_level and ((tonumber(g.change_level) or 0)<0 and "<" or ">") or "*"
                        points[#points+1]={x=x,y=y,name=M.clean(g.name),symbol=c,
                            crossZone=not not g.change_zone}
                    end
                    if map.seens(x,y) then
                        local trap=map(x,y,map.TRAP)
                        if trap and trap:knownBy(p) then
                            points[#points+1]={x=x,y=y,name=M.clean(trap.name),symbol="!"}
                        end
                        local o=map:getObject(x,y,1)
                        if o then points[#points+1]={x=x,y=y,name=M.item(o).name,symbol="$"} end
                    end
                end
            end
            row[x+1]=c
        end
        rows[y+1]=table.concat(row)
    end
    return {rows=rows,points=points,known=known,cells=map.w*map.h,waterOnly=waterOnly}
end
function M.quests(p)
    local out={}
    for id,q in pairs(p.quests or {}) do
        if type(q)=="table" then out[#out+1]={id=id,name=M.clean(q.name),status=q.status} end
    end
    return out
end
return M

