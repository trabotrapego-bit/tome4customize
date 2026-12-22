-- ToME4 Overhaul. GPL-3.0-or-later.
-- Shared surface renderer for the existing CharacterSheet dialog. All values
-- are derived on demand. The dialog stores selection and test inputs only.
local S=require "mod.class.combat.CombatScaling"
local H=require "mod.class.combat.HitCalculator"
local D=require "mod.class.combat.DamageCalculator"
local P=require "mod.class.combat.CombatPreview"
local Stats=require "mod.class.combat.CombatStats"
local A=require "mod.class.combat.AilmentSystem"
local L=S.label
local UI={}
local Bar=require "mod.class.combat.CombatBar"
local function n(v) return ("%.1f"):format(v or 0) end
local function pct(v) return n(v).."%" end
local function add(col,text,tip,click,zoneName)
	col[#col+1]={text=text,tip=tip,click=click,zoneName=zoneName}
end
local function title(col,text)
	add(col,"#e8c482##{bold}#"..text.."#{normal}##WHITE#")
	col[#col].header=true
end
local function row(col,name,value,tip,click)
	add(col,"#LIGHT_STEEL_BLUE#"..name.."#WHITE#   "..tostring(value),tip,click)
	col[#col].label=tostring(name)
	col[#col].value=tostring(value)
end
local function delta(a,b,inv)
	if not b or math.abs(a-b)<.05 then return "" end
	return ((a>b)~=not not inv and " #LIGHT_GREEN#" or " #LIGHT_RED#")..("(%+.1f)#LAST#"):format(a-b)
end
local function draw(d,cols,widths)
	local zone=d.c_desc
	local line=d.font_h+2
	local rows=math.max(2,math.floor((zone.h-10)/line)-1)
	local pages=1
	for _,col in ipairs(cols) do pages=math.max(pages,math.ceil(#col/rows)) end
	local page=math.min(d.oh_page or 1,pages)
	d.oh_page=page
	d.oh_scroll=function(by)
		d.oh_page=math.max(1,math.min(pages,page+by))
		if d.oh_page~=page then d:drawDialog(d.last_tab,d.oh_compare) end
	end
	local x=8
	local function paint(x,y,w,r)
		local text=r.text
		local plain=text:removeColorCodes()
		local tip=r.tip or text
		if d.font:size(plain)>w-5 then
			local lines=text:toTString():splitLines(math.max(30,w-24),d.font,2):extractLines(true)
			if lines[1] then text=lines[1]:toString().."#WHITE#..." end
		end
		local surface=zone.s
		if r.header then
			surface:erase(54,45,32,235,x,y,w,line-1)
			surface:erase(203,154,78,255,x,y,3,line-1)
		elseif math.floor((y-5)/line)%2==0 then surface:erase(48,61,69,94,x,y,w,line-1) end
		if r.resource then
			local left=x+math.max(math.floor(w*.21),r.columns.label+14)
			local right=x+w-8
			surface:drawColorStringBlended(d.font,r.label,x+8,y+1,196,213,231,false)
			Bar.paint(surface,left,y+math.floor((line-11)/2),right-r.columns.value-left-9,11,r.ratio,r.resource)
			surface:drawColorStringBlended(d.font,r.value,right-r.valueWidth,y+1,235,227,208,false)
		elseif r.control then
			local v=r.control
			local progress=v.ratio<.01 and "<1%" or ("%d%%"):format(math.floor(100*v.ratio+.0001))
			local tail=("%3.0f%%  %s"):format(v.immune*100,v.protect>0 and v.protect or "-")
			local left=x+math.max(math.floor(w*.26),d.font:size(v.name)+14)
			local right=x+w-math.max(119,d.font:size("100%   100%  2")+12)
			surface:drawColorStringBlended(d.font,v.name,x+8,y+1,196,213,231,false)
			Bar.paint(surface,left,y+math.floor((line-11)/2),right-left-6,11,v.ratio,v.key)
			surface:drawColorStringBlended(d.font,progress,right,y+1,237,208,151,false)
			surface:drawColorStringBlended(d.font,tail,x+w-d.font:size(tail)-6,y+1,212,221,234,false)
		elseif r.label and d.font:size(plain)<w-24 then
			surface:drawColorStringBlended(d.font,r.label,x+8,y+1,176,198,217,false)
			local px=math.min(x+w-d.font:size(r.value:removeColorCodes())-6,x+math.max(d.font:size(r.label:removeColorCodes())+16,math.floor(w*.43)))
			surface:drawColorStringBlended(d.font,r.value,px,y+1,239,239,234,false)
		else
			surface:drawColorStringBlended(d.font,text,x+8,y+1,255,255,255,false)
		end
		d:mouseZones({{x=x,y=y,w=w,h=line,name=r.zoneName,out_events=true,fct=function(button,_,_,_,_,_,_,event)
			local id=r.zoneName or (d.last_tab.."/"..x.."/"..y.."/"..page)
			if event=="out" then
				if game.tooltip.identity==id then game:tooltipHide() end
				return
			end
			if button=="left" and r.click and event~="motion" then r.click() return end
			if button=="wheelup" then d.oh_scroll(-1) return end
			if button=="wheeldown" then d.oh_scroll(1) return end
			-- Resolve full descriptions only on hover, once per rendered row.
			if type(tip)=="function" then tip=tip() or r.text end
			game:tooltipDisplayAtMap(game.w,game.h,tip,{id=id})
		end}},true)
	end
	for i,col in ipairs(cols) do
		local w=math.floor((zone.w-16)*widths[i])
		local first=#col<=rows and 1 or 1+(page-1)*rows
		for j=0,rows-1 do
			local r=col[first+j]
			if r then paint(x,5+line*j,w-8,r) end
		end
		x=x+w
	end
	if pages>1 then
		paint(8,rows*line,140,{text="#LIGHT_BLUE#< PgUp",click=function() d.oh_scroll(-1) end})
		paint(156,rows*line,110,{text=page.." / "..pages})
		paint(269,rows*line,140,{text="#LIGHT_BLUE#PgDn >",click=function() d.oh_scroll(1) end})
	end
	zone:update()
	d.changed=false
end

local function resources(col,a,s,d)
	local columns={}
	local function meter(kind,label,current,capacity,tip)
		row(col,label,n(current).." / "..n(capacity),tip)
		local r=col[#col]
		r.resource,r.ratio=kind,current/(kind=="life" and math.max(1,capacity) or capacity)
		r.columns,r.valueWidth=columns,d.font:size(r.value)
		Bar.reserveText(columns,d.font:size(label),r.valueWidth)
	end
	meter("life",L("Life","生命"),a.life,a.max_life,d.TOOLTIP_LIFE)
	if s.capacity>0 then meter("shield",L("Shield","护盾"),s.shield,s.capacity) end
end
local Description=require "mod.class.tooltip.Description"
local function effectTooltip(a,entry)
	return Description.effect(a,entry.id,entry.label)
end
local function sustainTooltip(a,entry)
	local t=a:getTalentFromId(entry.id)
	if not t or t.hide or not a.sustain_talents[entry.id] then return end
	return Description.talent(a,t,entry.label)
end
local function ailmentRows(col,p,target)
	for _,r in ipairs(p.ailments or {}) do
		local tip=Stats.formula()
		title(col,Stats.controlName(r.key,target)..(r.direct and L("  /  cross-tier"," · 跨阶") or L("  /  buildup"," · 异常累积")))
		row(col,Stats.school(r.school)..L(" power","强度"),n(r.power),tip)
		local resist=Stats.school(r.group)..L(" save","豁免")
		if target then
			row(col,resist,n(r.save),tip)
			row(col,L("Difference","强度差"),("%+.2f"):format(r.difference):gsub("0+$",""):gsub("%.$",""),tip)
			row(col,L("Rate / immunity","附着率 / 免疫"),Stats.percent(r.rate).." / "..Stats.percent(100*r.immune),tip)
			row(col,L("Added per hit","单次附着"),Stats.buildup(r),tip)
			if not r.direct then
				row(col,L("Progress","已有进度"),Stats.percent(r.current),tip)
				row(col,L("Proc on next hit","下次命中触发率"),"#GOLD#"..Stats.percent(r.chance).."#WHITE#",tip)
				if r.hits and r.hits>1 then
					row(col,L("Guaranteed in","连续命中保底"),L("%d hits","%d 次"):format(r.hits),tip)
				end
			end
			if r.cross then
				row(col,Stats.cross(r),Stats.tierText(r),tip)
			end
		else
			row(col,L("Opposed by","抵抗属性"),resist,tip)
			if r.cross then row(col,L("Cross-tier","跨阶效果"),Stats.cross(r),tip) end
		end
		local pair=p.dots[r.effect]
		if pair then row(col,L("On trigger / turn","触发后每回合"),Stats.range(p.dotMin[r.effect][1],pair[1]).." x "..pair[2],tip) end
	end
end
local function general(d,a,s,old)
	local left,mid,right={},{},{}
	title(left,L("Identity","单位信息"))
	row(left,L("Rank","阶级"),(a:TextRank()))
	row(left,L("Level","等级"),a.hide_level_tooltip and "?" or a.level)
	row(left,L("Race","种族"),a.descriptor and _t(a.descriptor.subrace or a.subtype,"birth descriptor name") or _t(a.subtype,"entity subtype"))
	row(left,L("Class","职业"),a.descriptor and _t(a.descriptor.subclass or a.type,"birth descriptor name") or _t(a.type,"entity type"))
	row(left,L("Size","体型"),(a:TextSizeCategory()))
	local faction=require("engine.Faction"):get(a.faction)
	row(left,L("Faction","阵营"),faction and faction.name or a.faction or "-")
	title(left,L("Attributes","基础属性"))
	for i,k in ipairs({"Str","Dex","Mag","Wil","Cun","Con","Lck"}) do
		local label=({L("Strength","力量"),L("Dexterity","敏捷"),L("Magic","魔法"),L("Willpower","意志"),L("Cunning","灵巧"),L("Constitution","体质"),L("Luck","幸运")})[i]
		local fn=a["get"..k]
		if fn then row(left,label,fn(a)..delta(fn(a),old and fn(old)),d["TOOLTIP_"..k:upper()]) end
	end
	if a.player then
		row(left,L("XP","经验"),("%d / %d"):format(a.exp,a:getExpChart(a.level+1) or 0))
		row(left,L("Load","负重"),("%d / %d"):format(a:getEncumbrance(),a:getMaxEncumbrance()))
		row(left,L("Lives","剩余生命次数"),a.easy_mode_lifes or 0)
	end
	row(left,L("Fatigue","疲劳"),pct(a:combatFatigue()))
	title(mid,L("Life and resources","生命与资源"))
	resources(mid,a,s,d)
	row(mid,L("Regen","每回合回复"),n(a.life_regen*(a.healing_factor or 1)))
	for _,v in ipairs(s.resources) do add(mid,v) end
	title(mid,L("Action speed","行动速度"))
	row(mid,L("Global","全局"),pct(100*a.global_speed))
	for _,k in ipairs({"movement","weapon","spell","mind"}) do
		row(mid,L(k,({movement="移动",weapon="攻击",spell="施法",mind="精神"})[k]),pct(100/a:getSpeed(k)))
	end
	title(mid,L("Combat","战斗概览"))
	local p=P.getSkillPreview(a)
	if p.min then
		row(mid,L("Normal hit","主手单击"),Stats.range(p.min.total,p.max.total))
		row(mid,L("Accuracy","准确"),n(p.accuracy),d.TOOLTIP_COMBAT_ATTACK)
		row(mid,L("Crit","暴击率"),pct(p.crit),d.TOOLTIP_COMBAT_CRIT)
	end
	row(mid,L("Armour","护甲"),n(s.armour),d.TOOLTIP_ARMOR)
	row(mid,L("Evasion","闪避值"),n(s.evasion),d.TOOLTIP_DEFENSE)
	if a~=game.player then
		local v=P.getSkillPreview(game.player,a,P.current())
		title(right,L("Against this unit","对该单位"))
		add(right,v.name)
		if v.reason then add(right,v.reason)
		else
			row(right,L("Hit","命中率"),pct(v.chance))
			row(right,L("Normal hit","非暴击"),Stats.range(v.min.total,v.max.total))
			ailmentRows(right,v,a)
			for k,r in pairs(v.max.parts) do
				add(right,Stats.damageName(k).."  "..L("Armour ","护甲 ")..pct(r.dr*100)..L("  Res ","  抗性 ")..pct(r.res))
			end
		end
	end
	title(right,L("Active effects","当前状态"))
	if a.oh_protect and a.oh_protect>0 then row(right,L("Control protection","抗连控"),a.oh_protect) end
	for _,v in ipairs(s.effects) do
		add(right,v.label,function() return effectTooltip(a,v) end,nil,v.id)
	end
	if #s.effects==0 then add(right,"-") end
	title(right,L("Sustained talents","维持天赋"))
	for _,v in ipairs(s.sustains) do
		add(right,"#LIGHT_GREEN#"..v.label.."#LAST#",function() return sustainTooltip(a,v) end,nil,v.id)
	end
	if #s.sustains==0 then add(right,"-") end
	draw(d,{left,mid,right},{.3,.34,.36})
end
local function attack(d,a,s,old)
	local left,mid,right={},{},{}
	local choices=P.list(a)
	local index=math.min(#choices,d.oh_selected or 1)
	title(left,L("Select a hit","选择攻击或天赋"))
	for i,v in ipairs(choices) do
		add(left,(i==index and "#GOLD#> " or "#LIGHT_BLUE#  ")..v.name,v.name,function()
			d.oh_selected=i
			d:drawDialog("attack",old)
		end)
	end
	local v=choices[index]
	local p=P.getSkillPreview(a,nil,v.t,v.hand)
	local prev=old and P.getSkillPreview(old,nil,v.t,v.hand)
	title(mid,v.name)
	if not p.min then add(mid,p.reason) draw(d,{left,mid,right},{.26,.38,.36}) return end
	local c=p.ctx
	if p.conditional then add(mid,L("#KHAKI#Conditional skill, base segment","#KHAKI#条件技能，显示基础段")) end
	if p.bomb then
		add(mid,L("Main explosion before terrain bonus","仅主爆炸，未计地形"))
		row(mid,L("Tier vs tier 1 MORE","相对一阶 MORE"),pct(c.more[1]))
		if c.more[2]~=0 then row(mid,L("Gem effect MORE","宝石特效 MORE"),pct(c.more[2])) end
	end
	row(mid,L("Base","基础伤害"),Stats.range(p.lo,p.hi),d.TOOLTIP_COMBAT_DAMAGE)
	for k,val in pairs(c.flat or {}) do row(mid,L("Added ","附加 ")..Stats.damageName(k),n(val)) end
	row(mid,L("Effectiveness","伤害效用"),pct(100*(c.effectiveness or c.flatScale or 1)))
	row(mid,L("Normal hit","非暴击单击"),Stats.range(p.min.total,p.max.total))
	row(mid,L("Mean","平均伤害"),n(p.avg)..delta(p.avg,prev and prev.avg))
	row(mid,L("Critical hit","暴击单击"),Stats.range(p.critMin.total,p.critMax.total))
	row(mid,L("Hits","攻击次数"),p.count)
	row(mid,L("Action cost","行动时间"),n(p.time)..L(" turns"," 回合"))
	if p.time>0 then row(mid,L("Expected / turn","每回合期望"),n(p.expected/p.time),L("Before target defences, including critical hits.","未指定目标，计入暴击和攻击次数。")) end
	title(mid,L("Accuracy and critical hits","命中与暴击"))
	row(mid,L("Accuracy","准确"),n(p.accuracy)..delta(p.accuracy,prev and prev.accuracy),d.TOOLTIP_COMBAT_ATTACK)
	row(mid,L("Range","射程"),p.range or "-")
	row(mid,L("Base crit","基础暴击"),pct(p.baseCrit))
	row(mid,L("Crit chance","最终暴击"),pct(p.crit)..delta(p.crit,prev and prev.crit),d.TOOLTIP_COMBAT_CRIT)
	row(mid,L("Multiplier","暴击倍率"),pct(100*p.critMult))
	row(mid,L("Armour penetration","护甲穿透"),n(c.apr),d.TOOLTIP_COMBAT_APR)
	local dest=a~=game.player and game.player or nil
	if dest then
		local r=P.getSkillPreview(a,dest,v.t,v.hand)
		row(mid,L("Against you","对你的命中率"),r.reason or pct(r.chance))
		row(mid,L("Distance penalty","距离惩罚"),pct(100*(1-(r.factor or 1))))
	end
	title(right,L("Damage by type","伤害构成"))
	for k,raw in pairs(p.max.raw) do
		local lo=p.min.raw[k] or 0
		row(right,Stats.damageName(k),Stats.range(lo,raw))
		row(right,L("Mean / share","均值 / 占比"),n((lo+raw)/2).." / "..pct((lo+raw)*50/math.max(.01,p.avg)))
		row(right,L("Penetration","抗性穿透"),pct(a:combatGetResistPen(k)))
	end
	add(right,d.oh_open and L("#GOLD#[-] Calculation","#GOLD#[-] 收起计算") or L("#GOLD#[+] Calculation","#GOLD#[+] 展开计算"),L("Click for conversion and multipliers","点击查看转换与增伤"),function()
		d.oh_open=not d.oh_open d:drawDialog("attack",old)
	end)
	if d.oh_open then
		for _,step in ipairs(p.max.steps) do
			local phase=step.phase=="skill" and L("Skill","技能") or L("Gear","装备")
			local tag=step.gain and " + " or " > "
			row(right,phase.."  "..Stats.damageName(step.from)..tag..Stats.damageName(step.to),pct(step.percent).."  ("..n(step.amount)..")")
		end
		for k,b in pairs(p.max.detail) do
			row(right,L("Base ","转换后基础 ")..Stats.damageName(k),n(b.base))
			local attuned=a.staff_attunement_more and a.staff_attunement_more[k]
			if attuned and attuned>0 then
				row(right,L("Staff attunement","法杖调谐增伤"),("+%d%%"):format(attuned),L("Included in the multiplier below. Bonuses to the same type from both staves add together.","已计入下方的乘算倍率。双持时，两把法杖对同类伤害的加成先相加。"))
			end
			if b.inherited_more and b.inherited_more>1 then
				local bonus = ("%+.1f"):format(100*(b.inherited_more-1)):gsub("%.0$","")
				row(right,L("Summoner bonus","召唤者增伤"),bonus.."%",L("Includes the summoner's current bonuses for this damage type. Already counted in the multiplier below.","随召唤者的装备和增益变化。只计算适用于该伤害类型的独立增伤，已计入下方倍率。"))
			end
			local multiplier = ("%.3f"):format(b.more):gsub("0+$",""):gsub("%.$","")
			row(right,L("Increase / multiplier","加算增伤 / 乘算倍率"),("%g%%  ×%s"):format(tonumber(n(b.inc)),multiplier),L("Increases and reductions (INC) add together. More and less modifiers (MORE) multiply.","普通增伤和减伤先相加（INC），各项独立倍率再相乘（MORE）。"))
		end
	end
	title(right,L("Ailment powers","异常施加强度"))
	for _,group in ipairs({"physical","magical","mental"}) do
		local power=A.getPower(a,{school=group})
		row(right,Stats.school(group),n(power)..delta(power,old and A.getPower(old,{school=group})),Stats.formula())
	end
	ailmentRows(right,p)
	draw(d,{left,mid,right},{.26,.38,.36})
end
local function defence(d,a,s,old)
	local left,mid,right={},{},{}
	local prev=old and Stats.getSnapshot(old)
	title(left,L("Survival","生存能力"))
	resources(left,a,s,d)
	row(left,L("Healing factor","治疗倍率"),pct((a.healing_factor or 1)*100))
	row(left,L("Recovery","回复"),n(a.life_regen*(a.healing_factor or 1)))
	for _,v in ipairs(s.shields) do add(left,v) end
	row(left,L("Armour","护甲"),n(s.armour)..delta(s.armour,prev and prev.armour),d.TOOLTIP_ARMOR)
	row(left,L("Extra physical DR","额外物理减伤"),pct(a.physical_reduction))
	row(left,L("Block","格挡"),n(a.block or a.combat_block or 0),d.TOOLTIP_COMBAT_BLOCK)
	row(left,L("Evasion","闪避值"),n(s.evasion)..delta(s.evasion,prev and prev.evasion),d.TOOLTIP_DEFENSE)
	row(left,L("Ranged","远程闪避值"),n(s.ranged))
	title(left,L("Test incoming hits","模拟来袭击中"))
	local function input(key,label,default)
		local v=d[key] or default
		row(left,label,"#LIGHT_BLUE#["..v.."]",L("Click to edit","点击输入数值"),function()
			game:registerDialog(require("engine.dialogs.GetQuantity").new(label,L("Reference value","参考数值"),v,1000000,function(q)
				if q then d[key]=q d:drawDialog("defence",old) end
			end,1))
		end)
		return v
	end
	local acc=input("oh_acc",L("Accuracy","敌方准确"),100)
	row(left,L("Evade","参考闪避率"),pct(100-H.chance(acc,s.evasion,S.playerSide(a))))
	local hit=input("oh_hit",L("Physical hit","物理击中"),100)
	local samples={50,100,200,500}
	if hit~=50 and hit~=100 and hit~=200 and hit~=500 then samples[#samples+1]=hit end
	for _,v in ipairs(samples) do
		local dr=D.reduction(s.armour,v,not S.playerSide(a),a.physical_reduction)
		row(left,v.."  >  "..pct(100*dr),n(v*(1-dr)),L("Armour only, before resistance.","仅计算护甲与额外物理减伤，尚未应用物理抗性。"))
	end
	title(mid,L("Resistance / cap / excess","实际抗性 / 上限 / 溢出"))
	for i,v in ipairs(s.resists) do
		row(mid,Stats.damageName(v.key),("%.1f / %.0f / +%.1f %%"):format(v.value,v.cap,v.over)..delta(v.value,prev and prev.resists[i].value),
			L("All + type, then cap. Penetration only removes positive resistance.","全抗与类型抗性相加后套用上限。穿透只能扣除正抗性。"))
	end
	row(mid,L("Absolute","绝对抗性"),pct(a.resists.absolute))
	row(mid,L("Flat (all)","固定减伤"),n(a.flat_damage_armor and a.flat_damage_armor.all))
	row(mid,L("Damage taken","承受伤害变化"),pct((a.shock_taken or 0)+(a.increased_taken or 0)))
	for k,conversions in pairs(a.damage_taken_as or {}) do
		for to,v in pairs(conversions) do row(mid,Stats.damageName(k).." > "..Stats.damageName(to),pct(v)) end
	end
	title(right,L("Physical / spell / mental saves","物理 / 法术 / 精神豁免"))
	add(right,("%.0f     /     %.0f     /     %.0f"):format(a:combatPhysicalResist(),a:combatSpellResist(),a:combatMentalResist()))
	add(right,L("100% triggers an effect · Hover for formula","累积满 100% 触发 · 悬停查看公式"),Stats.formula())
	local active,immune={},{}
	for i,v in ipairs(s.controls) do
		if v.value>0 then active[#active+1]=v end
		if v.immune>0 or prev and prev.byKey[v.key] and prev.byKey[v.key].immune~=v.immune then
			immune[#immune+1]={name=v.name,text=pct(100*v.immune)..delta(v.immune*100,prev and prev.byKey[v.key] and prev.byKey[v.key].immune*100)}
		end
	end
	if (a.oh_protect or 0)>0 then row(right,L("Hard control guard","抗连控保护"),a.oh_protect..L(" turns"," 回合")) end
	if #active>0 then
		title(right,L("Buildup  /  Progress  /  Immunity  /  Guard","控制累积  /  进度  /  免疫  /  保护"))
		table.sort(active,function(x,y) return x.ratio>y.ratio end)
		for _,v in ipairs(active) do
			add(right,v.name,("#GOLD#%s   %.1f / %.1f#WHITE#   %.1f%%\n"):format(v.name,v.value,v.max,v.ratio*100)..Stats.formula())
			right[#right].control=v
		end
	end
	if #immune>0 then
		title(right,L("Control resistance","控制抵抗"))
		for _,v in ipairs(immune) do row(right,v.name,v.text) end
	end
	title(right,L("Ailment resistance","异常抵抗"))
	for _,x in ipairs({{"cut","流血"},{"poison","中毒"},{"burn","点燃"},{"shock","感电"}}) do
		row(right,L(x[1],x[2]),pct(100*(a[x[1].."_immune"] or 0)))
	end
	draw(d,{left,mid,right},{.31,.34,.35})
end
function UI.talentInfo(a,t)
	local raw=math.max(0,a:getTalentLevelRaw(t)-(a.item_talent_levels_learnt and a.item_talent_levels_learnt[t.id] or 0))
	local level=a:getTalentLevel(t)
	local mastery=a:getTalentMastery(t) or 1
	local bonus=level/math.max(.01,mastery)-raw
	local text=("#GOLD#%s#WHITE#  %.1f  %+.1f  x %.2f  = %.2f"):format(L("Ranks + bonus x mastery","投入 + 加级 × 精通"),raw,bonus,mastery,level)
	local profile=P.profile(t)
	if not profile then return text end
	local p=P.getSkillPreview(a,nil,t)
	if not p.min then return text.."\n"..p.reason,p.reason end
	local nextp=P.getSkillPreview(a,nil,t,nil,level+mastery)
	local tags={L(p.category,({Spell="法术",Mind="精神",Physical="物理",Ranged="远程",Melee="近战"})[p.category] or "攻击"),Stats.damageName(p.ctx.kind)}
	for _,r in ipairs(p.ailments) do
		tags[#tags+1]=Stats.controlName(r.key,a)
		text=text..("\n%s   %s %.1f → %s%s"):format(Stats.controlName(r.key,a),Stats.school(r.school),r.power,Stats.school(r.group),L(" save","豁免"))
	end
	if profile.ground then tags[#tags+1]=L("Area","范围") end
	if profile.ranged or t.proj_speed then tags[#tags+1]=L("Projectile","投射物") end
	text=text.."\n"..table.concat(tags," / ")
	text=text.."\n"..L("Base  ","基础  ")..Stats.range(p.lo,p.hi).."   "..L("Effect  ","效用  ")..pct(100*(p.ctx.effectiveness or p.ctx.flatScale or 1)).."   "..L("Crit  ","暴击  ")..pct(p.baseCrit)
	local hit=L("Hit  ","单击  ")..Stats.range(p.min.total,p.max.total).." x"..p.count
	text=text.."\n"..hit
	for _,step in ipairs(p.max.steps) do
		text=text.."\n"..Stats.damageName(step.from)..(step.gain and " + " or " > ")..Stats.damageName(step.to).."  "..pct(step.percent)
	end
	if nextp.min and raw<(t.points or 1) then text=text..L("   Next  ","   下一级  ")..Stats.range(nextp.min.total,nextp.max.total) end
	if profile.conditional then text=text..L(" (base segment)","（基础段）") end
	return text,hit..(profile.conditional and L(" (base segment)","（基础段）") or "")
end
function UI.talents(d,groups)
	local cols={{},{},{}}
	local count=0
	local rows=math.max(2,math.floor((d.c_desc.h-10)/(d.font_h+3))-1)
	local function nextcol()
		local col=cols[1+math.floor(count/rows)%3]
		count=count+1
		return col
	end
	for _,g in ipairs(groups) do
		if g.type_name then title(nextcol(),g.type_name) end
		for _,v in ipairs(g.talents) do
			local t=v.talent
			local col=nextcol()
			local text=v.desc
			if not P.profile(t) then
				text=(UI.talentInfo(d.actor,t).."\n"):toTString()
				text:merge(v.desc)
				text.oh_tip=v.desc.oh_tip
			end
			add(col,(t.mode=="activated" and "#LIGHT_GREEN#" or "#LIGHT_BLUE#")..v.name,text,function()
				for i,entry in ipairs(P.list(d.actor)) do
					if entry.t==t then d.oh_selected=i d.c_attack:select() break end
				end
			end)
		end
	end
	draw(d,cols,{.333,.333,.334})
end
function UI.equipment(d,desc)
	local a=d.actor
	local v=P.list(a)[d.oh_selected or 1] or {}
	local p=P.getSkillPreview(a,nil,v.t,v.hand)
	local old=d.oh_compare
	local b=old and P.getSkillPreview(old,nil,v.t,v.hand)
	if not p.min then return desc end
	local s=Stats.getSnapshot(a)
	local prev=old and Stats.getSnapshot(old)
	local summary=("#GOLD#%s#WHITE#   %s%s   %s %s%s   %s %s%s\n%s %s%s   %s %s%s\n"):format(
		v.name or p.name,Stats.range(p.min.total,p.max.total),delta(p.avg,b and b.avg),
		L("Accuracy","准确"),n(p.accuracy),delta(p.accuracy,b and b.accuracy),L("Crit","暴击"),pct(p.crit),delta(p.crit,b and b.crit),
		L("Armour","护甲"),n(s.armour),delta(s.armour,prev and prev.armour),L("Evasion","闪避"),n(s.evasion),delta(s.evasion,prev and prev.evasion))
	if prev then
		for _,group in ipairs({"physical","magical","mental"}) do
			for _,field in ipairs({"powers","saves"}) do
				local change=delta(s[field][group],prev[field][group])
				if change~="" then summary=summary..Stats.school(group)..(field=="powers" and L(" power","强度") or L(" save","豁免"))..change.."  " end
			end
		end
		for i,r in ipairs(s.resists) do
			local change=delta(r.value,prev.resists[i].value)
			if change~="" then summary=summary..Stats.damageName(r.key)..change.."  " end
		end
		for i,r in ipairs(s.controls) do
			local change=delta(r.immune*100,prev.byKey[r.key] and prev.byKey[r.key].immune*100)
			if change~="" then summary=summary..r.name..change.."  " end
		end
	end
	local ts=(summary.."\n"):toTString()
	ts:merge(desc)
	return ts
end
function UI.draw(d,kind,old)
	local a=d.actor
	d.oh_compare=old
	local stats=Stats.getSnapshot(a)
	if kind=="general" then general(d,a,stats,old)
	elseif kind=="attack" then attack(d,a,stats,old)
	elseif kind=="defence" then defence(d,a,stats,old) end
end
return UI
