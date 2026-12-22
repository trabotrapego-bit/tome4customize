-- ToME4 Overhaul. GPL-3.0-or-later.
-- Tooltip fonts are independent of HUD/console fonts. Measure the same runs
-- that are drawn, including an icon's advance and each face's real baseline.
local Theme = {}
Theme.__index = Theme
local floor, max = math.floor, math.max
local palette = {
	bg={8,8,7}, head={33,28,22}, bronze={119,99,74}, line={81,67,50},
	gold={200,170,120}, value={219,217,206}, label={163,158,148},
	magic={136,136,255}, good={120,196,135}, bad={208,94,94}, muted={137,131,122},
}
Theme.colors = palette
local toned = {
	WHITE=palette.value, ANTIQUE_WHITE=palette.value, GREY=palette.muted,
	GOLD=palette.gold, YELLOW=palette.gold, LIGHT_GREEN=palette.good,
	GREEN=palette.good, LIGHT_RED=palette.bad, RED=palette.bad,
	LIGHT_BLUE={144,175,213}, LIGHT_STEEL_BLUE=palette.label,
	BLUE={126,155,243}, DARK_BLUE={123,138,204}, DARK_RED={191,99,90},
	UMBER={186,144,100}, VIOLET={188,142,226}, CRIMSON=palette.bad,
}
local function ink(v, base)
	if v[3] then
		if v[2]==0 and v[3]==255 and v[4]==0 then return palette.good end
		if v[2]==111 and v[3]==255 and v[4]==131 then return palette.label end
		if v[2]==17 and v[3]==51 and v[4]==243 then return toned.BLUE end
		if v[2]==255 and v[3]==255 and v[4]==255 then return palette.value end
		return {v[2],v[3],v[4]}
	end
	local c=colors[v[2]]
	return toned[v[2]] or (c and {c.r,c.g,c.b}) or base
end

local function face(path, size, backup)
	if fs.exists(path) or path:find("^/oh%-tooltip/") then
		local ok, f=pcall(core.display.newFont,path,size,true)
		if ok and f then return f, true end
	end
	return core.display.newFont(backup,size,true), false
end
Theme.paths={sc="/data/font/tooltip/NotoSansCJKsc-",latin="/oh-tooltip/Fontin-"}
local hei="/data/font/zh_hans/WenQuanYiMicroHei.ttf"
local serif="/data/font/DroidSerif.ttf"
function Theme.new(scale, fallback, paths)
	paths=paths or Theme.paths
	local sc,latin=paths.sc,paths.latin
	local self=setmetatable({scale=scale, faces={}, fallback=fallback}, Theme)
	local function size(n) return max(9,floor(scale*n+.5)) end
	for name,spec in pairs{title={22,20},body={17,16},note={14,14}} do
		local title=name=="title"
		local f={}
		f.en,f.fontin=face(latin..(title and "SmallCaps" or "Regular")..".ttf",size(spec[1]),serif)
		f.zh,f.noto=face(sc..(title and "Medium" or "Regular")..".otf",size(spec[2]),hei)
		f.num=name=="body" and face(latin.."Regular.ttf",size(18),serif) or f.en
		f.cache,f.absent={},{}
		self.faces[name]=f
	end
	self.step=self.faces.body.en:lineSkip()+math.max(1,floor(2*scale))
	self.icon=size(20)
	return self
end

local function ascent(f)
	return f.ascent and f:ascent() or floor(f:lineSkip()*.8)
end
local function choose(self, faces, ch, numeric)
	local key=numeric and ("n"..ch) or ch
	local f=faces.cache[key]
	if f then return f,faces.absent[key] end
	f=numeric and faces.num or (ch:byte()<128 and faces.en or faces.zh)
	if f.hasGlyph and not f:hasGlyph(ch) then
		if faces.zh:hasGlyph(ch) then f=faces.zh
		elseif faces.en:hasGlyph(ch) then f=faces.en
		elseif self.fallback and self.fallback:hasGlyph(ch) then f=self.fallback
		else f=faces.en faces.absent[key]="?" end
	end
	faces.cache[key]=f
	return f,faces.absent[key]
end
local function measure(f, str, style)
	local old=f:getStyle()
	if old~=style then f:setStyle(style) end
	local w=f:simplesize(str) or 0
	if old~=style then f:setStyle(old) end
	return w
end
local function glyphs(str)
	return str:gmatch("[%z\1-\127\194-\244][\128-\191]*")
end
local closing="，。、！？：；）】》”’」％…"
local opening="（【《“‘「"
-- Break Latin text between words and Chinese text between characters.
-- Fall back to splitting overlong unbroken names one code point at a time.
function Theme:wrap(text, width, role, tint, solid)
	local faces=self.faces[role or "body"]
	local base=tint or palette.value
	local c, prev, style=base,base,"normal"
	local lines,line={}, {w=0,up=0,down=0}
	local gap=math.max(1,floor(2*self.scale))
	local function flush()
		if #line==0 then return end
		line.h=max(line.up+line.down+gap,role=="body" and self.step or 0)
		lines[#lines+1]=line
		line={w=0,up=0,down=0}
	end
	local function append(f,str,w,uid)
		local up=uid and floor(w*.86) or ascent(f)
		local h=uid and w or f:lineSkip()
		local tail=line[#line]
		if not uid and tail and tail.f==f and tail.c==c and tail.style==style and not tail.uid then
			tail.str=tail.str..str
		else
			line[#line+1]={f=f,str=str,x=line.w,c=c,style=style,up=up,uid=uid,w=w}
		end
		line.w=line.w+w
		line.up=max(line.up,up)
		line.down=max(line.down,h-up)
	end
	local function word(f,str)
		if str=="" or (line.w==0 and str:match("^%s+$")) then return end
		local w=measure(f,str,style)
		if line.w+w>width then
			flush()
			if str:match("^%s+$") then return end
		end
		if w<=width then append(f,str,w) return end
		for ch in glyphs(str) do
			w=measure(f,ch,style)
			if line.w+w>width then flush() end
			append(f,ch,w)
		end
	end
	local ts=type(text)=="string" and text:toTString() or text
	for _,v in ipairs(ts) do
		if v==true then flush()
		elseif type(v)=="string" then
			local run, font, kind="",nil,nil
			for ch in glyphs(v) do
				local k=ch:match("[%d%%]") and "number" or ch:match("%s") and "space" or ch:byte()<128 and "latin" or "wide"
				if (ch=="." or ch=="," or ch=="/") and kind=="number" then k="number" end
				local f,replacement=choose(self,faces,ch,k=="number")
				local join=k=="wide" and (closing:find(ch,1,true) or opening:find(run,1,true))
				if f~=font or k~=kind or (k=="wide" and not join) then
					if font then word(font,run) end
					font,kind,run=f,k,""
				end
				run=run..(replacement or ch)
			end
			if font then word(font,run) end
		elseif type(v)=="table" then
			if v[1]=="color" and not solid then
				if v[2]=="LAST" then c=prev else prev,c=c,ink(v,base) end
			elseif v[1]=="font" then
				style=(role=="title" and v[2]=="bold") and "normal" or v[2]
			elseif v[1]=="uid" and __uids[v[2]] then
				if line.w+self.icon+5>width then flush() end
				append(nil,nil,self.icon+5,v[2])
			end
		end
	end
	flush()
	return lines
end

function Theme:draw(s,line,x,y,outline)
	for _,r in ipairs(line) do
		local dx,dy=x+r.x,y+line.up-r.up
		if r.uid then
			local e=__uids[r.uid]
			if e and game.level then
				local icon=e:getEntityFinalSurface(game.level.map.tiles,self.icon,self.icon)
				if icon then s:merge(icon,dx,dy+2) end
			end
		else
			local f=r.f
			local old=f:getStyle()
			if old~=r.style then f:setStyle(r.style) end
			if outline then
				for _,d in ipairs({-1,1}) do
					s:drawStringBlended(f,r.str,dx+d,dy,12,9,7,false)
					s:drawStringBlended(f,r.str,dx,dy+d,12,9,7,false)
				end
			end
			s:drawStringBlended(f,r.str,dx,dy,r.c[1],r.c[2],r.c[3],false)
			if old~=r.style then f:setStyle(old) end
		end
	end
end
return Theme
