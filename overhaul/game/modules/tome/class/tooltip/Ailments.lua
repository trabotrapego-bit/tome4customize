-- ToME4 Overhaul. GPL-3.0-or-later.
-- Build-up uses the same art as the active effect. Knockback is instantaneous.
local Bar=require "mod.class.combat.CombatBar"
local C=require("mod.class.tooltip.Theme").colors
local floor,min,max=math.floor,math.min,math.max
local Ailments={}
local statusColors={beneficial=C.good,detrimental=C.bad,neutral=C.label,sustain=C.gold}
local function entity(kind)
	local p=game.player
	local def
	if kind=="knockback" then def=p:getTalentFromId(p.T_KNOCKBACK)
	else def=require("mod.class.combat.AilmentSystem").definition(p,kind) end
	return def and def.display_entity
end

-- Each group owns its own measured line. Reserve the count before accepting
-- a cell so the last visible effect can never overlap the overflow label.
function Ailments.append(out,theme,opt,width,full)
	local scale=theme.scale
	local stroke=max(2,floor(2.5*scale+.5))
	local size=floor(30*scale+.5)+2*(stroke+2)
	local gap=floor(5*scale+.5)
	local gutter=floor(12*scale+.5)
	local label=theme:wrap(opt.label,width,"note",C.gold,true)[1]
	local start=label.w+gutter
	local row
	local function newRow()
		row={icons={},group=opt.group,status=opt.group~="buildup",label=not row and label or nil,
			w=width,h=size+gap,size=size,stroke=stroke,gap=gap}
		out[#out+1]=row
	end
	newRow()
	local x=start
	for i,m in ipairs(opt.icons) do
		local rest=#opt.icons-i
		local marker=not full and rest>0 and theme:wrap("+"..rest,width,"note",C.gold,true)[1]
		local right=width-(marker and marker.w+gap or 0)
		local color=statusColors[m.status]
		local available=right-start-size-gap
		local names=theme:wrap(m.name,available,"note",color or C.label,true)
		local tail=m.tail and theme:wrap(m.tail,available,"note",C.value,true)[1]
		local w,h=tail and tail.w or 0,tail and tail.h or 0
		for _,line in ipairs(names) do
			w=max(w,line.w)
			h=h+line.h
		end
		local cellWidth=size+gap+w
		if x+cellWidth>right and #row.icons>0 then
			if not full then
				out.more=true
				break
			end
			newRow()
			x=start
		end
		row.h=max(row.h,h+gap)
		row.icons[#row.icons+1]={meter=m,entity=m.art or entity(m.kind),color=color,labels=names,value=tail,h=h,x=x,w=cellWidth}
		row.marker=marker
		row.hidden=marker and rest or 0
		x=x+cellWidth+gutter
	end
end

-- The square brush follows the centre of the track, clockwise from noon.
-- Each straight stretch is a single rectangle, including the corner joint.
local function progress(s,x,y,size,stroke,m)
	local c=Bar.color(m.kind)
	local side=size-stroke
	local half=floor(side/2)
	local left=max(1,floor(4*side*min(1,m.ratio)+.5))
	x=x+half
	local function segment(dx,dy,length)
		if left<=0 then return end
		local n=min(length,left)
		local ex,ey=x+dx*n,y+dy*n
		s:erase(c[1],c[2],c[3],255,min(x,ex),min(y,ey),stroke+math.abs(ex-x),stroke+math.abs(ey-y))
		x,y,left=ex,ey,left-n
	end
	segment(1,0,side-half)
	segment(0,1,side)
	segment(-1,0,side)
	segment(0,-1,side)
	segment(1,0,half)
	s:erase(255,237,199,255,x,y,stroke,stroke)
end

function Ailments.draw(s,theme,row,x,y)
	local size,stroke=row.size,row.stroke
	local inset=stroke+2
	local art=size-inset*2
	local top=y+floor((row.h-size)/2)
	if row.label then theme:draw(s,row.label,x,y+floor((row.h-row.label.h)/2)) end
	if row.marker then theme:draw(s,row.marker,x+row.w-row.marker.w,y+floor((row.h-row.marker.h)/2)) end
	for _,cell in ipairs(row.icons) do
		local left=x+cell.x
		local border=cell.color or C.bronze
		local edge=row.status and 2 or 1
		s:erase(border[1],border[2],border[3],255,left,top,size,size)
		s:erase(40,36,30,255,left+edge,top+edge,size-edge*2,size-edge*2)
		s:erase(3,3,2,255,left+inset-1,top+inset-1,art+2,art+2)
		local icon=cell.entity and cell.entity:getEntityFinalSurface(nil,art,art)
		if icon then s:merge(icon,left+inset,top+inset) end
		if not row.status then progress(s,left+1,top+1,size-2,stroke,cell.meter) end
		local tx,ty=left+size+row.gap,y+floor((row.h-cell.h)/2)
		for _,line in ipairs(cell.labels) do
			theme:draw(s,line,tx,ty)
			ty=ty+line.h
		end
		if cell.value then theme:draw(s,cell.value,tx,ty) end
	end
end
return Ailments
