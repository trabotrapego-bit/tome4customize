-- ToME4 Overhaul. GPL-3.0-or-later.
local S=require "mod.class.combat.CombatScaling"
local P=require "mod.class.combat.CombatPreview"
local Stats=require "mod.class.combat.CombatStats"
local L=S.label
local UI={}
function UI.build(a,x,y,viewer)
	if viewer and not Stats.visible(a,viewer) then return end
	local player=game.player
	local ts=tstring{}
	ts:add({"uid",a.uid})
	ts.oh_meters={}
	local index=0
	local meta={kind="unit",id="unit:"..a.uid, rows={}}
	ts.oh_tip=meta
	local function line(text,opts)
		index=index+1
		meta.rows[index]=opts
		ts:merge((text.."#WHITE#"):toTString())
		ts:add(true)
	end
	local function lossText(loss)
		local function amount(v)
			if v>0 and v<1 then return "<1" end
			return ("%.0f"):format(v)
		end
		local lo,hi=amount(loss.low),amount(loss.high)
		return L("Est. -","预计 -")..lo..(lo~=hi and L("–","～")..hi or "")
	end
	local function vital(kind,name,value,mx,loss)
		local tail=("%.0f / %.0f"):format(value,mx)
		local estimate=loss and loss.high>0 and lossText(loss) or nil
		local data={name=name,kind=kind,ratio=value/math.max(1,mx),max=mx,tail=tail,loss=loss,estimate=estimate}
		line(name.."  "..tail..(estimate and "  "..estimate or "")..(loss and loss.kill and "  "..loss.kill or ""),{meter=data})
		ts.oh_meters[#ts.oh_meters+1]=data
	end
	local s=Stats.getSnapshot(a)
	local rank,color=a:TextRank()
	local reaction=a:reactionToward(player)
	local hostile=reaction<0 and a~=player
	local side=a==player and L("You","自己") or hostile and L("#LIGHT_RED#Hostile","#LIGHT_RED#敌对") or reaction>0 and L("#LIGHT_GREEN#Ally","#LIGHT_GREEN#友方") or L("Neutral","中立")
	line(color..a:getName().."#WHITE#  "..(a.hide_level_tooltip and "?" or "Lv."..a.level).."  "..rank.."  "..side)
	meta.title=a.image and tstring{{"uid",a.uid},a:getName()} or a:getName()
	meta.rows[1]={text=(a.hide_level_tooltip and "?" or "Lv."..a.level).."   "..color..rank.."#LAST#   "..side,center=true}
	local dist=player.x and a.x and core.fov.distance(player.x,player.y,a.x,a.y) or 0
	line(("#ANTIQUE_WHITE#%s / %s   %d %s"):format(_t(a.type,"entity type"),_t(a.subtype,"entity subtype"),dist,L(dist==1 and "tile" or "tiles","格")))
	meta.rows[index]={center=true,muted=true}
	local skill=hostile and P.aimed()
	local p=skill and P.profile(skill) and P.getSkillPreview(player,a,skill)
	local forecast=P.forecast(p,a,s.pools)
	if p and not p.reason and forecast then
		ts.oh_attack=index+1
		local name=p.name..(p.count>1 and (" ×%d"):format(p.count) or "")
		if p.ground then name=name..L(" · per tick"," · 单次") end
		if p.conditional then name=name..L(" · base"," · 基础段") end
		local rates=L("Hit ","命中 ")..Stats.percent(p.chance).."    "..L("Crit ","暴击 ")..Stats.percent(p.crit)
		line(name.."    "..rates,{attack={name=name,rates=rates}})
	elseif p and p.reason and not S.active(a.invulnerable) then
		line("#LIGHT_RED#"..p.reason,{center=true})
	end
	vital("life",L("Life","生命"),a.life,a.max_life,forecast and forecast.life)
	if s.capacity>0 then vital("shield",L("Shield","护盾"),s.shield,s.capacity,forecast and forecast.shield) end
	if S.active(a.invulnerable) then line(L("#VIOLET#Invulnerable","#VIOLET#无敌")) end
	if a.summon_time then line(L("Summon turns  ","召唤剩余回合  ")..a.summon_time) end
	for i,r in ipairs(s.resources) do line(r,{detail=hostile or i>2}) end
	local function weight(v)
		local part=p and p.max and p.max.raw[v.key] or 0
		return (part>0 and 1000 or 0)+(v.value<0 and 200 or 0)+math.abs(v.value)
	end
	table.sort(s.resists,function(x,y)
		local a,b=weight(x),weight(y)
		if a==b then return x.key<y.key end
		return a>b
	end)
	local res,allRes,imm={},{},{}
	for _,v in ipairs(s.resists) do
		local tint=v.value<0 and "#LIGHT_RED#" or v.value>0 and "#LIGHT_GREEN#" or "#GREY#"
		local entry=Stats.damageName(v.key)..tint..(" %.0f%%#LAST#"):format(v.value)
		allRes[#allRes+1]=entry
		if weight(v)>0 then res[#res+1]=entry end
	end
	if #allRes>0 then
		local label=L("Resists: ","抗性：")
		line(label..table.concat(allRes,"   "),{resists=res,allRes=allRes,label=label,detail=#res==0})
	end
	if (a.oh_protect or 0)>0 then line(L("#GOLD#Control protection  ","#GOLD#抗连控保护  ")..a.oh_protect) end
	table.sort(s.controls,function(x,y)
		if x.ratio==y.ratio then return x.key<y.key end
		return x.ratio>y.ratio
	end)
	-- The text stays complete for map logs. Only the visual layout folds rows.
	local function group(kind,title,entries)
		if #entries==0 then return end
		local labels={}
		for i,m in ipairs(entries) do labels[i]=m.name..(m.tail and " "..m.tail or "") end
		line(title.."  "..table.concat(labels,"  "),{group=kind,label=title,icons=entries})
	end
	local controls,statuses,sustains={},{},{}
	for _,c in ipairs(s.controls) do
		if c.value>0 then
			local m={kind=c.key,name=c.name,ratio=c.ratio,tail=c.ratio<.01 and "<1%" or ("%d%%"):format(math.floor(100*c.ratio+.0001))}
			controls[#controls+1]=m
			ts.oh_meters[#ts.oh_meters+1]=m
		end
	end
	for _,v in ipairs(s.effects) do
		local tail=v.turns and L(v.turns==1 and "%d turn" or "%d turns","%d 回合"):format(v.turns) or L("Active","持续")
		statuses[#statuses+1]={kind=v.id,name=v.name,tail=tail,status=v.status,art=a.tempeffect_def[v.id].display_entity}
	end
	for _,v in ipairs(s.sustains) do
		sustains[#sustains+1]={kind=v.id,name=v.label,status="sustain",art=a:getTalentFromId(v.id).display_entity}
	end
	group("buildup",L("Build-up","附着"),controls)
	group("status",L("Effects","状态"),statuses)
	group("sustain",L("Sustains","维持"),sustains)
	line(("%s  %+.1f      %s  %.0f%%"):format(L("Regen","每回合回复"),a.life_regen*(a.healing_factor or 1),L("Speed","行动速度"),a.global_speed*100),
		{detail=true,cells={L("Regen","每回合回复"),("%+.1f"):format(a.life_regen*(a.healing_factor or 1)),L("Speed","行动速度"),("%.0f%%"):format(a.global_speed*100)}})
	line(("%s  %.0f      %s  %.0f"):format(L("Armour","护甲"),s.armour,L("Evasion","闪避值"),s.evasion),
		{detail=true,cells={L("Armour","护甲"),("%.0f"):format(s.armour),L("Evasion","闪避值"),("%.0f"):format(s.evasion)}})
	if not hostile then line(("%s %.0f"):format(L("Accuracy","准确"),s.accuracy),{detail=true}) end
	for _,c in ipairs(s.controls) do if c.immune>=1 then imm[#imm+1]=c.name end end
	if #imm>0 then line(L("#GOLD#Immune:  ","#GOLD#免疫：")..table.concat(imm,"  "),{detail=true}) end
	if forecast then
		line(L("All hits land. Only guaranteed criticals count. Random blocks, redirects and special defenses may change the result.",
			"按全部命中计算，暴击率达到 100% 才计入暴击。随机格挡、伤害转移等特殊防御可能改变结果。"),{detail=true,muted=true})
		for _,r in ipairs(p.ailments) do
			local effect=Stats.controlName(r.key,a)
			local pair=p.dots[r.effect]
			if not r.direct then
				line(effect.."  #GOLD#"..Stats.buildup(r).."#LAST#"..L("   Proc ","   触发 ")..Stats.percent(r.chance),{detail=true})
			end
			if r.direct or r.turns>0 then line(Stats.cross(r).."  "..Stats.tierText(r),{detail=true}) end
			if pair and pair[1]>0 and r.amount>0 then
				line(("%s  %s%s x%d"):format(effect,Stats.range(p.dotMin[r.effect][1],pair[1]),L("/turn","/回合"),pair[2]),{detail=true})
			end
		end
	end
	a:triggerHook{"Actor:tooltip",ts=ts,x=x,y=y,seen_by=viewer}
	meta.shortcut=a==player and L("C  Character sheet","C  角色面板") or L("Shift+C  Character sheet","Shift+C  角色面板")
	line("#LIGHT_BLUE#"..meta.shortcut,{shortcut=true})
	return ts
end
return UI
