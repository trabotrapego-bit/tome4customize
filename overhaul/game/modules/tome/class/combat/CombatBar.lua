-- ToME4 Overhaul. GPL-3.0-or-later.
-- Rectangle drawing on the same SDL surface as the labels. No glyph bars.
local Bar={}
local colors={
	life={204,66,57},shield={64,155,222},stun={224,157,59},freeze={68,187,236},
	electrocute={162,122,241},pin={123,185,89},sleep={111,145,225},silence={166,136,219},
	blind={177,162,128},confusion={218,112,171},disarm={212,116,66},default={201,156,89},
}
function Bar.color(kind)
	return colors[kind] or colors.default
end
-- Life and shield share one pair of text columns per unit. Measure both
-- rows before drawing so the shorter value cannot lengthen its track.
function Bar.reserveText(columns,labelWidth,valueWidth)
	columns.label=math.max(columns.label or 0,labelWidth)
	columns.value=math.max(columns.value or 0,valueWidth)
end

-- Inset relative to the current fill. The empty track always remains empty.
function Bar.segments(width,ratio,loss,mx)
	local function pixel(r)
		if r<=0 then return 0 end
		return math.max(1,math.floor(math.min(1,r)*width+.5))
	end
	local fill=pixel(ratio)
	if not loss or not mx or mx<=0 or loss.high<=0 then return fill,fill,fill end
	local least=pixel(ratio-loss.high/mx)
	local most=pixel(ratio-loss.low/mx)
	if loss.low>0 and fill>0 then most=math.min(most,fill-1) end
	least=math.min(least,most)
	if loss.high>loss.low and most>0 and loss.low<ratio*mx then least=math.min(least,most-1) end
	return fill,least,most
end
function Bar.paint(s,x,y,w,h,ratio,kind,metal,loss,mx)
	local c=Bar.color(kind)
	x,y,w,h=math.floor(x),math.floor(y),math.floor(w),math.floor(h)
	if w<5 or h<5 then return end
	local fill,least,most=Bar.segments(w-4,ratio,loss,mx)
	if metal then
		s:erase(104,88,66,255,x,y,w,h)
		s:erase(4,4,3,255,x+1,y+1,w-2,h-2)
		s:erase(31,30,26,255,x+2,y+2,w-4,h-4)
		c={c[1]*.78+21,c[2]*.78+19,c[3]*.78+16}
	else
		s:erase(84,84,79,255,x,y,w,h)
		s:erase(9,13,17,255,x+1,y+1,w-2,h-2)
		s:erase(34,40,47,255,x+2,y+2,w-4,h-4)
	end
	if fill>0 then
		local shield=kind=="shield"
		local bright=shield and {110,204,245} or {245,157,55}
		local shade=shield and {39,101,156} or {154,72,25}
		if most<fill or least<most then c=shield and {34,88,145} or {142,38,35} end
		for i=0,h-5 do
			local k=1.04-.24*i/math.max(1,h-5)
			s:erase(c[1]*k,c[2]*k,c[3]*k,255,x+2,y+2+i,fill,1)
			if most>least then
				s:erase(shade[1],shade[2],shade[3],255,x+2+least,y+2+i,most-least,1)
				for col=least-i%7,most-1,7 do
					local l,r=math.max(least,col),math.min(most,col+3)
					if r>l then s:erase(bright[1],bright[2],bright[3],255,x+2+l,y+2+i,r-l,1) end
				end
			end
			if fill>most then
				s:erase(bright[1]*k,bright[2]*k,bright[3]*k,255,x+2+most,y+2+i,fill-most,1)
			end
		end
		if least>0 then s:erase(math.min(255,c[1]+32),math.min(255,c[2]+32),math.min(255,c[3]+32),255,x+2,y+2,least,1) end
	end
end
return Bar
