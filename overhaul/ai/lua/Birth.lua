-- Use the same option trees as the character creator, including unlocks,
-- parent/child relationships and dynamically regenerated combinations.
local M = {}
local function allowed(list)
    local out = {}
    for _,entry in ipairs(list or {}) do
        if not entry.locked then
            if entry.nodes then
                for _,child in ipairs(entry.nodes) do
                    if not child.locked then out[#out+1]={parent=entry.id,id=child.id} end
                end
            else out[#out+1]=entry.id end
        end
    end
    return out
end
function M.options(b)
    local selected = {}
    for k,v in pairs(b.descriptors_by_type) do if type(v)=="string" then selected[k]=v end end
    return {world=allowed(b.all_campaigns), difficulty=allowed(b.all_difficulties),
        permadeath=allowed(b.all_permadeaths), races=allowed(b.all_races),
        classes=allowed(b.all_classes), sex={"Male","Female"},selected=selected}
end
local function choice(list,id,parent)
    for i,item in ipairs(list) do
        if not item.locked then
            if item.nodes then
                if not parent or item.id == parent then
                    for _,c in ipairs(item.nodes) do if not c.locked and c.id==id then return c end end
                end
            elseif item.id==id then return item,i end
        end
    end
    error("Unavailable or locked option: "..tostring(id))
end
function M.select(b,c,create)
    for _,a in ipairs{{"world","all_campaigns","c_campaign","campaignUse"},
        {"difficulty","all_difficulties","c_difficulty","difficultyUse"},
        {"permadeath","all_permadeaths","c_permadeath","permadeathUse"}} do
        if c[a[1]] then
            local item,i=choice(b[a[2]],c[a[1]])
            b[a[3]].c_list.sel=i
            b[a[4]](b,item)
        end
    end
    if c.random then
        local name=b.c_name.text
        b:randomBirth()
        b.c_name.text=name
    else
        if c.sex then
            assert(c.sex=="Female" or c.sex=="Male","Invalid sex")
            b.c_male.checked=c.sex=="Male"
            b.c_female.checked=not b.c_male.checked
            b:setDescriptor("sex",c.sex)
        end
        if c.subrace then b:raceUse(choice(b.all_races,c.subrace,c.race)) end
        if c.subclass then b:classUse(choice(b.all_classes,c.subclass,c.class)) end
    end
    local options=M.options(b)
    if create then
        local d=options.selected
        choice(b.all_campaigns,d.world)
        choice(b.all_difficulties,d.difficulty)
        choice(b.all_permadeaths,d.permadeath)
        choice(b.all_races,d.subrace,d.race)
        if #b.all_classes>0 then choice(b.all_classes,d.subclass,d.class) end
        assert(not b.ui_by_ui[b.c_ok].hidden,"Incomplete character")
        b:atEnd("created")
    end
    return options
end
return M

