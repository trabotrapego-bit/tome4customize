-- ToME4 Overhaul. GPL-3.0-or-later. Only used in disposable matrix games.
local Key=require "engine.Key"
local Mouse=require "engine.Mouse"
local L=require("mod.class.combat.CombatScaling").label
local T={}
local function key(sym)
	local input=Key.current
	assert(input:receiveKey(sym,false,false,core.key.modState("alt"),false,nil,false),"unhandled tooltip key "..sym)
	input:receiveKey(sym,false,false,core.key.modState("alt"),false,nil,true)
end
-- Synthetic events do not update SDL's polled modifier. Emulate both halves.
local originalMod
local function alt(held,ctrl,sym)
	if held then
		assert(not originalMod)
		originalMod=core.key.modState
		core.key.modState=function(mod)
			if mod=="alt" then return true end
			return originalMod(mod)
		end
	else
		core.key.modState=assert(originalMod)
		originalMod=nil
	end
	sym=sym or Key._LALT
	local input=Key.current
	assert(input:receiveKey(sym,ctrl or false,false,held,false,nil,not held))
	if held then input:receiveKey(sym,ctrl or false,false,true,false,nil,false) end
	assert(game.tooltip.expanded==held)
end
local function wheel(button)
	Mouse.current:receiveMouse(button,game.w/2,game.h/2,false)
	Mouse.current:receiveMouse(button,game.w/2,game.h/2,true)
end
local function show(ts,extra)
	game:tooltipDisplayAtMap(game.w,game.h,ts,extra)
	local tt=game.tooltip
	assert(tt:active() and tt.last_display_x>=0 and tt.last_display_y>=0)
	assert(tt.last_display_x+tt.w<=game.w and tt.last_display_y+tt.h<=tt:tooltip_bound_y2())
	return tt.card
end
-- Use an actual targeting coroutine, without casting a spell or consuming a
-- turn. The preview changes while the cursor remains on the very same tile.
local function aim(a,b,shot)
	local P=require "mod.class.combat.CombatPreview"
	local tt=game.tooltip
	local target=game.target.target
	local oldX,oldY,oldEntity=target.x,target.y,target.entity
	local oldResists,life,mx,shield,cap=b.resists,b.life,b.max_life,b.damage_shield_absorb,b.damage_shield_absorb_max
	local bolt=a:getTalentFromId(a.T_LIGHTNING)
	local rank=a.talents[bolt.id]
	a.talents[bolt.id]=2
	b.resists={FIRE=50,COLD=-20,PHYSICAL=25,LIGHTNING=10,ACID=20,ARCANE=10}
	local p=P.getSkillPreview(a,b,bolt)
	b.max_life=math.ceil(p.max.total*2)
	b.life=math.ceil(b.max_life*.82)
	b.damage_shield_absorb=math.max(1,math.floor(p.min.total*.4))
	b.damage_shield_absorb_max=b.damage_shield_absorb*2
	local x,y=game.level.map:getTileToScreen(b.x,b.y,true)
	local function refresh()
		game.tooltip_x,game.tooltip_y=x,y
		tt:displayAtMap(b.x,b.y,game.w,game.h,nil,false,1)
		for _,row in ipairs(tt.card.rows) do
			if row.meter and row.meter.kind=="life" then return row.meter.loss end
		end
		error("missing life bar")
	end
	local function selectTarget(t,button)
		local tx,ty
		local co=coroutine.create(function()
			tx,ty=game:targetGetForPlayer{type="bolt",talent=t,range=10,no_start_scan=true,nowarning=true}
		end)
		assert(coroutine.resume(co))
		assert(game.target_mode=="exclusive" and P.aimed().id==t.id)
		local loss=assert(refresh())
		if t==bolt then
			assert(loss.low>0 and loss.high>loss.low)
			local before=game.target.target_type.talent
			game.target.target_type.talent=a:getTalentFromId(a.T_FLAME)
			assert(assert(refresh()).low~=loss.low,"switching skills refreshes the same tile")
			game.target.target_type.talent=before
			assert(assert(refresh()).low==loss.low)
			local guarded=b:addTemporaryValue("invulnerable",1)
			b.oh_ui_rev=b.oh_ui_rev+1
			assert(not refresh())
			b:removeTemporaryValue("invulnerable",guarded)
			b.oh_ui_rev=b.oh_ui_rev+1
			assert(refresh())
			local original=config.settings.font_scale
			shot("aim-range")
			config.settings.font_scale=125
			tt:toScreen(game.w,game.h,1)
			shot("aim-scaled")
			config.settings.font_scale=original
			tt:toScreen(game.w,game.h,1)
			b.life=(loss.low+loss.high)/2
			b.oh_ui_rev=b.oh_ui_rev+1
			assert(refresh().kill==L("May kill","可能击杀"))
			shot("aim-lethal")
			b.life=loss.low
			b.oh_ui_rev=b.oh_ui_rev+1
			assert(refresh().kill==L("Lethal","预计击杀"))
			b.life=b.max_life
			b.oh_ui_rev=b.oh_ui_rev+1
		end
		alt(true)
		assert(game:targetMouse(button,x,y,nil,nil,"button"))
		assert(coroutine.status(co)=="dead" and not P.aimed())
		if button=="left" then assert(tx==b.x and ty==b.y,"left confirms")
		else assert(not tx and not ty,"right cancels") end
		assert(not refresh() and tt.expanded)
		alt(false)
	end
	assert(not refresh() and not tt:handleKey(Key._F9))
	selectTarget(bolt,"left")
	selectTarget(a:getTalentFromId(a.T_FLAME),"right")
	a.talents[bolt.id]=rank
	b.resists,b.life,b.max_life,b.damage_shield_absorb,b.damage_shield_absorb_max=oldResists,life,mx,shield,cap
	target.x,target.y,target.entity=oldX,oldY,oldEntity
	b.oh_ui_rev=b.oh_ui_rev+1
	print("[OH TEST] targeting, forecast, Alt left confirms, right cancels")
end
function T.meters(a,b,x,y,shot)
	local tt=game.tooltip
	local oldLife,oldMax=b.life,b.max_life
	b.life,b.max_life=10008,10008
	local oldS,oldA,oldM=b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max
	b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max=1,45,200
	local function count(card)
		local n,rows,life,shield,stun=0,0
		local seen={}
		local prev=math.huge
		for _,r in ipairs((card or tt.card).rows) do
			if r.meter and r.meter.kind=="life" then life=r
			elseif r.meter and r.meter.kind=="shield" then shield=r
			elseif r.meter then error("Unexpected bar "..r.meter.kind)
			elseif r.icons and not r.status then
				rows=rows+1
				local edge=0
				for _,cell in ipairs(r.icons) do
					local m=cell.meter
					if m.kind=="stun" then stun=true end
					assert(not seen[m.kind] and m.ratio>0 and m.ratio<=prev)
					assert(cell.entity and not cell.entity.image:find("default.png",1,true),m.kind)
					assert(cell.x>=edge and cell.h<=r.h and r.size<=r.h)
					local text=cell.value.w
					for _,line in ipairs(cell.labels) do text=math.max(text,line.w) end
					edge=cell.x+r.size+r.gap+text
					assert(edge<=r.w)
					if m.ratio<.01 then assert(m.tail=="<1%") end
					seen[m.kind],prev=true,m.ratio
					n=n+1
				end
			end
		end
		assert(life.columns==shield.columns and life.columns.label==math.max(life.cells[1].w,shield.cells[1].w))
		assert(life.columns.value==math.max(life.cells[2].w,shield.cells[2].w))
		assert(life.meter.ratio==1 and shield.meter.ratio==45/200)
		return n,rows,stun
	end
	game.tooltip_x,game.tooltip_y=game.level.map:getTileToScreen(x,y,true)
	tt:displayAtMap(x,y,game.w,game.h,nil,true,1)
	local n,rows,stun=count()
	assert(#tt.parts>=2 and not tt.expanded and n>0 and n<=4 and rows==1 and stun,"compact icons and terrain")
	shot("map-stack")
	alt(true)
	assert(tt.expanded and count()==4,"all control meters")
	b.oh_ui_rev=b.oh_ui_rev+1
	tt:displayAtMap(x,y,game.w,game.h,nil,false,1)
	assert(tt.expanded and count()==4)
	shot("unit-detail")
	-- Exercise every icon in a single tooltip, including the instantaneous
	-- knockback talent. Restore the original dummy before combat resumes.
	local A=require "mod.class.combat.AilmentSystem"
	local control,immobile=b.oh_control,b.never_move
	b.oh_control,b.never_move={},nil
	for kind,pct in pairs{stun=72,freeze=31,electrocute=91,pin=51,knockback=39,silence=.1,
		confusion=66,disarm=11,sleep=46,blind=21,fear=59,stone=81,slow=8} do
		A.addBuildup(b,kind,A.getThreshold(b,kind)*pct/100)
	end
	tt:displayAtMap(x,y,game.w,game.h,nil,false,1)
	n,rows,stun=count()
	assert(tt.expanded and n==#A.order and rows>1 and stun,"wrapped control icons")
	-- The Windows launcher tracks the original twelve non-stun icons.
	print("[OH TEST] buildup icons",n-1,rows)
	print("[OH TEST] total control icons",n)
	shot("ailments")
	local Layout=require "mod.class.tooltip.Layout"
	local large=require("mod.class.tooltip.Theme").new(1.25,tt.font)
	local narrow=Layout.build(large,tt.parts,true,360,460)
	assert(count(narrow)==#A.order and narrow.scroll>0)
	Layout.paint(narrow,narrow.scroll)
	assert(narrow.tex)
	b.oh_control.stun.value=0
	b.oh_ui_rev=b.oh_ui_rev+1
	tt:displayAtMap(x,y,game.w,game.h,nil,false,1)
	alt(false)
	n,rows,stun=count()
	assert(not tt.expanded and rows==1 and n>0 and n<12 and not stun,"folded icons without stun")
	b.oh_control={}
	b.oh_ui_rev=b.oh_ui_rev+1
	tt:displayAtMap(x,y,game.w,game.h,nil,false,1)
	n,rows=count()
	assert(n==0 and rows==0,"empty buildup group")
	b.oh_control,b.never_move=control,immobile
	b.oh_ui_rev=b.oh_ui_rev+1
	tt:displayAtMap(x,y,game.w,game.h,nil,false,1)
	alt(true,false,Key._RALT)
	game.key:triggerVirtual("LOCK_TOOLTIP")
	local id=tt.identity
	tt:displayAtMap(a.x,a.y,game.w,game.h,nil,true,1)
	assert(tt.locked and tt.identity==id and tt.expanded)
	game.key:triggerVirtual("LOCK_TOOLTIP")
	assert(not tt.locked)
	tt:displayAtMap(a.x,a.y,game.w,game.h,nil,true,1)
	assert(tt.identity~=id and tt.expanded and tt.container.scrollbar.pos==0)
	alt(false,false,Key._RALT)
	game.tooltip_x,game.tooltip_y=game.level.map:getTileToScreen(a.x,a.y,true)
	shot("self")
	-- The same map renderer must show actual effects and sustained talents on
	-- both units, with its own fold limit independent of incomplete buildup.
	local function checkStatuses(unit,name)
		local tmp,sustains=unit.tmp,unit.sustain_talents
		unit.tmp={
			[unit.EFF_REGENERATION]={dur=3,power=5},
			[unit.EFF_SPEED]={dur=1,power=.2},
			[unit.EFF_BURNING]={dur=0,power=3},
			[unit.EFF_CUT]={dur=2,power=4},
		}
		unit.sustain_talents={[unit.T_ARCANE_POWER]={}}
		local function check(card)
			local seen,n,hidden={},0,0
			local groups={}
			for _,row in ipairs(card.rows) do
				if row.status then
					assert(card.full or not groups[row.group])
					groups[row.group]=true
					hidden=hidden+row.hidden
					local edge=0
					for _,cell in ipairs(row.icons) do
						local m=cell.meter
						assert(not m.ratio and not seen[m.kind] and cell.color and cell.entity)
						assert(not cell.entity.image:find("default.png",1,true),m.kind)
						assert(cell.x>=edge and cell.h<=row.h)
						local width=cell.value and cell.value.w or 0
						for _,line in ipairs(cell.labels) do width=math.max(width,line.w) end
						edge=cell.x+row.size+row.gap+width
						assert(edge<=row.w)
						seen[m.kind],n=m,n+1
					end
				end
			end
			assert(groups.status and groups.sustain and n+hidden==5)
			assert(seen[unit.T_ARCANE_POWER] and not seen[unit.T_ARCANE_POWER].tail)
			if card.full then
				assert(n==5 and seen[unit.EFF_REGENERATION].tail==L("4 turns","4 回合"))
				assert(seen[unit.EFF_BURNING].tail==L("1 turn","1 回合"))
			end
		end
		unit.oh_ui_rev=(unit.oh_ui_rev or 0)+1
		game.tooltip_x,game.tooltip_y=game.level.map:getTileToScreen(unit.x,unit.y,true)
		tt:displayAtMap(unit.x,unit.y,game.w,game.h,nil,true,1)
		assert(not tt.expanded and tt.card.more)
		check(tt.card)
		if unit==b then assert(count()>0) end
		shot("buff-"..name)
		alt(true)
		assert(tt.expanded)
		check(tt.card)
		if unit==b then
			assert(count()==4)
			shot("buff-detail")
		end
		local small=Layout.build(large,tt.parts,true,360,460)
		check(small)
		Layout.paint(small,small.scroll)
		assert(small.tex)
		alt(false)
		if unit==b then aim(a,b,shot) end
		unit.tmp,unit.sustain_talents=tmp,sustains
		unit.oh_ui_rev=unit.oh_ui_rev+1
	end
	checkStatuses(a,"self")
	checkStatuses(b,"enemy")
	print("[OH TEST] self and enemy buffs, debuffs, sustains and folding")
	game:tooltipHide()
	local d=require("mod.dialogs.CharacterSheet").new(b)
	game:registerDialog(d)
	d.__showup=nil
	d.c_defence:select()
	shot("defence-active")
	game:unregisterDialog(d)
	b.life,b.max_life=oldLife,oldMax
	b.damage_shield,b.damage_shield_absorb,b.damage_shield_absorb_max=oldS,oldA,oldM
end
function T.status(shot)
	alt(true)
	assert(game.tooltip.expanded)
	shot("status-detail")
	alt(false)
end

local function equipment(a,x,y,shot)
	local tt=game.tooltip
	local Object=require "mod.class.Object"
	local function sword(other)
		local o=Object.new{
			type="weapon",subtype="greatsword",slot="MAINHAND",slot_forbid="OFFHAND",
			image="object/artifact/wintertide.png",display="/",color=colors.SLATE,
			name=other and L("Steel greatsword","钢制巨剑") or L("Winterwatch, engraved greatsword of the northern sentinels","守冬者之誓 · 北境哨卫的霜纹精钢巨剑"),
			desc=L("A line of silver runes runs the length of the blade.","银色符文沿剑脊延伸至剑尖。"),
			material_level=3,encumber=3,require={stat={str=11}},cost=60,no_unique_lore=true,
			combat={dam=other and 18 or 23,damrange=1.5,apr=4,physcrit=other and 6 or 3,physspeed=1,dammod={str=1.2},talented="sword"},
			wielder={combat_armor=other and 6 or 3,combat_def=other and 1 or 5,combat_atk=other and 8 or 10,
				max_life=other and 24 or 43,resists={COLD=other and 4 or 12},life_regen=1.5,combat_apr=3,
				combat_spellpower=8,combat_physresist=8,combat_mentalresist=5,combat_spellresist=6},
		}
		o:resolve() o:resolve(nil,true)
		o.identified=true
		return o
	end
	local o,other=sword(),sword(true)
	o.identified=false
	local unknown=o:getDesc({},nil,nil,a)
	assert(show(unknown).tint[1]==180 and not unknown.oh_tip.firstAffix)
	o.identified=true
	for _,flags in ipairs{{},{egoed=1},{egoed=1,greater_ego=1},{egoed=2,greater_ego=2},{rare=true},{unique=true},{unique=true,randart=true},{unique=true,legendary=true}} do
		for k,v in pairs(flags) do o[k]=v end
		local card=show(o:getDesc({},nil,nil,a))
		local expected=o:getDisplayColor()
		for i=1,3 do assert(card.tint[i]==expected[i] and card.head[1][1].c[i]==expected[i],"item quality colour") end
		for k in pairs(flags) do o[k]=nil end
	end
	o.unique="OH_TOOLTIP_SWORD"
	local desc=o:getDesc({},{other},nil,a)
	assert(not desc.oh_tip.comparing)
	show(desc)
	shot("item")
	local compare=o:getDesc({force_compare=true},{other},nil,a)
	assert(compare.oh_tip.comparing and compare.oh_tip.summary:toString():find("%+"))
	local anchor={left=math.floor(game.w*.65)}
	local brief=show(compare,anchor)
	shot("compare")
	alt(true,true)
	local detail=show(compare,anchor)
	assert(detail.full and #detail.rows>#brief.rows and tt.last_display_x+tt.w==anchor.left)
	shot("compare-detail")
	alt(false,true)
	assert(tt.card==brief and not tt.expanded)
	local map=game.level.map
	local _,i=map:addObject(x,y,o)
	local _,j=map:addObject(x,y,other)
	local pile=tt:getTooltipAtMap(x,y)
	local ids={}
	for _,part in ipairs(pile) do if part.oh_tip then ids[part.oh_tip.id]=true end end
	assert(ids["item:"..o.uid] and ids["item:"..other.uid],"both visible floor items")
	show(pile)
	shot("floor")
	map:removeObject(x,y,j)
	map:removeObject(x,y,i)
	local d=require("mod.dialogs.ShowStore").new(L("Blacksmith","铁匠铺"),{o,other},a:getInven("INVEN"),nil,nil,
		function() end,nil,function(_,item) return tostring(item.cost or 1) end,true,true,nil,{store={purse=120}},a)
	game:registerDialog(d)
	d.__showup=nil
	d:setFocus(d.c_store)
	game:takeScreenshot()
	local item=d.c_store.c_inven.list[1]
	d:select(item,true)
	assert(tt.card and tt.identity=="item:"..item.object.uid)
	shot("store")
	game:unregisterDialog(d)
	local pack=a:getInven("INVEN")
	table.insert(pack,o)
	local inv=require("mod.dialogs.ShowEquipInven").new(nil,a,nil,function() end)
	game:registerDialog(inv)
	inv.__showup=nil
	inv:setFocus(inv.c_inven)
	game:takeScreenshot()
	for _,entry in ipairs(inv.c_inven.c_inven.list) do
		if entry.object==o then inv:select(entry,true) break end
	end
	assert(tt.card and tt.identity=="item:"..o.uid)
	shot("inventory")
	local original=core.key.modState
	local ctrl=false
	core.key.modState=function(mod)
		if mod=="ctrl" then return ctrl end
		return original(mod)
	end
	local ok,err=pcall(function()
		ctrl=true
		inv.key:receiveKey(Key._LCTRL,true,false,false,false,nil,false)
		assert(tt.old_text.oh_tip.comparing==not not a:getInven(o:wornInven())[1])
		alt(true,true)
		assert(tt.expanded)
		inv.key:triggerVirtual("LOCK_TOOLTIP_COMPARE")
		assert(tt.locked)
		shot("locked")
		inv.key:triggerVirtual("LOCK_TOOLTIP_COMPARE")
		ctrl=false
		inv.key:receiveKey(Key._LCTRL,false,false,false,false,nil,true)
		assert(not tt.locked and not tt.old_text.oh_tip.comparing and tt.expanded)
		alt(false)
	end)
	core.key.modState=original
	assert(ok,err)
	game:unregisterDialog(inv)
	table.removeFromList(pack,o)
end

local function hazards(a,b,x,y,shot)
	local trap=require("mod.class.Trap").new{name=L("Fire trap","火焰陷阱"),image="trap/blast_fire01.png",
		unided_name=L("Hidden device","隐蔽机关"),detect_power=9,disarm_power=17,pressure_trap=true,triggered=function() end,
		desc=L("A burst of flame engulfs the surrounding area.","触发时释放烈焰，灼烧附近的目标。")}
	assert(not trap:tooltip(x,y))
	trap:setKnown(a,true)
	assert(not trap:tooltip(x,y):toString():find(trap.desc,1,true))
	trap:identify(true)
	local projectile=require("mod.class.Projectile").new{name=L("Fire bolt","火焰弹"),src=b,x=x,y=y}
	projectile.project={def={x=a.x,y=a.y,typ={friendlyfire=25,selffire=true}}}
	local ground=game.level.map(x,y,game.level.map.TERRAIN):tooltip(x,y)
	local stack={trap:tooltip(x,y),projectile:tooltip(x,y),ground}
	assert(stack[1].oh_tip.prose==trap.desc and stack[2].oh_tip.summary and ground.oh_tip.kind=="terrain")
	show(stack)
	shot("hazards")
	alt(true)
	shot("hazards-detail")
	alt(false)
	game:tooltipHide()
end

local function fonts(tt,shot)
	local Theme=require "mod.class.tooltip.Theme"
	local Layout=require "mod.class.tooltip.Layout"
	local fallback=Theme.new(1.25,tt.font,{sc="/missing/",latin="/oh-tooltip/missing-"})
	assert(not fallback.faces.title.fontin and not fallback.faces.body.noto)
	local normal=tt.theme
	assert(fallback.faces.body.zh:hasGlyph("火") and fallback.faces.body.en:hasGlyph("A"))
	local mixed="生命 +41.5%  Life  防御 Defence"
	local rich=("Fontin & Noto  字体回退\n"..mixed.."\n"..("oversized"):rep(15)):toTString()
	local sample=Layout.build(fallback,{rich},true,340,400)
	for _,line in ipairs(sample.rows) do assert(line.w<=306,"mixed line overflow") end
	Layout.paint(sample,0)
	assert(sample.tex)
	local before=config.settings.font_scale
	config.settings.font_scale=125
	show(rich)
	assert(tt.theme.scale>normal.scale)
	shot("scaled")
	config.settings.font_scale=before
	game:tooltipHide()
	print("[OH TEST] font fallback and scaling")
end

local function scroll(a,shot)
	local tt=game.tooltip
	local d=require("mod.dialogs.CharacterSheet").new(a)
	game:registerDialog(d)
	d.__showup=nil
	d:switchTo("general")
	local ts=tstring{"Fontin 123.4%  ·  混排",true,("LongestWord"):rep(12)}
	for i=1,90 do ts:add(true,("#GOLD#%02d#LAST#   生命 Life  +42    ·    14.2%%"):format(i)) end
	local anchor={id="scroll-test"}
	local card=show(ts,anchor)
	assert(card.more and card.scroll==0 and not tt:handleWheel("wheeldown",true))
	alt(true)
	local page=d.oh_page
	local bar=tt.container.scrollbar
	card=show(ts,anchor)
	assert(tt.expanded and card.scroll>card.view and bar.pos==0)
	wheel("wheeldown")
	assert(bar.pos==card.rows[4].y and d.oh_page==page,"wheel routed to tooltip")
	tt:toScreen(0,0,100000)
	assert(bar.pos==card.rows[4].y,"no automated scrolling")
	wheel("wheelup")
	assert(bar.pos==0)
	key(Key._PAGEDOWN)
	assert(bar.pos==card.view and d.oh_page==page,"one page")
	shot("scroll")
	key(Key._PAGEUP)
	assert(bar.pos==0)
	for i=1,8 do key(Key._PAGEDOWN) end
	assert(bar.pos==bar.max)
	ts:add(true,"Updated")
	show(ts:clone(),anchor)
	assert(tt.expanded and bar.pos>0)
	show(ts,{id="different"})
	assert(tt.expanded and bar.pos==0)
	-- Focus loss can clear the modifier without a key-up in this window.
	core.key.modState=originalMod
	originalMod=nil
	tt:toScreen(0,0,1)
	assert(not tt.expanded and bar.pos==0)
	game:tooltipHide()
	assert(not tt:handleKey(Key._F9))
	game:unregisterDialog(d)
end
function T.run(a,b,x,y,shot)
	local tt=game.tooltip
	hazards(a,b,x,y,shot)
	fonts(tt,shot)
	local t=a:getTalentFromId(a.descriptor.subclass=="Archmage" and a.T_FLAME or a.T_STUNNING_BLOW_ASSAULT)
	local ts=a:getTalentFullDescription(t)
	assert(ts.oh_tip.kind=="skill")
	local card=show(ts)
	shot("skill")
	alt(true)
	assert(tt.expanded and tt.card~=card)
	shot("skill-detail")
	local data=require "mod.class.interface.TooltipsData"
	show(data.TOOLTIP_LIFE)
	assert(tt.expanded)
	alt(false)
	assert(not tt.expanded)
	shot("hud")
	tt.add_map_str={b:tooltip(),a:tooltip()}
	game.tooltip_x,game.tooltip_y=0,0
	tt:displayAtMap(0,0,game.w,game.h,nil,true,1)
	assert(tt.parts and #tt.parts>=2)
	game.tooltip_x,game.tooltip_y={},{}
	shot("log")
	game:tooltipHide()
	equipment(a,x,y,shot)
	scroll(a,shot)
	local faces=tt.theme.faces
	print("[OH TEST] tooltip",faces.title.fontin and faces.body.fontin,faces.title.noto and faces.body.noto)
end
return T
