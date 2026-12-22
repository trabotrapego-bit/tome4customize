-- ToME4 Overhaul. GPL-3.0-or-later.
-- Flatten a tooltip into measured rows. The first title and the controls stay
-- outside the scroll area. Only the visible viewport ever becomes a texture.
local Theme=require "mod.class.tooltip.Theme"
local C=Theme.colors
local L=require("mod.class.combat.CombatScaling").label
local Bar=require "mod.class.combat.CombatBar"
local Ailments=require "mod.class.tooltip.Ailments"
local floor,min,max=math.floor,math.min,math.max
local Layout={}
local function plain(ts) return ts:toString():removeColorCodes():match("^%s*(.-)%s*$") end

local function addLines(out,theme,text,width,opt)
	opt=opt or {}
	local role=opt.role or opt.title and "title" or opt.note and "note" or "body"
	local color=opt.color or (opt.title or opt.section) and C.gold or opt.muted and C.label or opt.note and C.muted
	local lines=theme:wrap(text,width,role,color,opt.title and opt.color or opt.note)
	if opt.limit and #lines>opt.limit then
		-- Reserve the measured ellipsis width before trimming a wrapped
		-- paragraph. Never split the byte sequence of a CJK character.
		local mark=theme:wrap("…",width,role,color or C.muted)[1]
		lines=theme:wrap(text,width-mark.w,role,color,opt.title and opt.color or opt.note)
		local last=lines[opt.limit]
		mark[1].x=last.w
		last[#last+1]=mark[1]
		last.w=last.w+mark.w
	end
	if opt.title and #lines==2 and lines[2].w<width*.55 then
		local balanced=theme:wrap(text,floor(width*.73),role,color,opt.color)
		if #balanced==2 then lines=balanced end
	end
	for i,line in ipairs(lines) do
		if opt.limit and i>opt.limit then out.more=true break end
		line.center=opt.center or opt.title or opt.section or opt.note
		out[#out+1]=line
	end
end
local function rule(out)
	if #out>0 and not out[#out].rule then out[#out+1]={rule=true,h=13,w=0} end
end
local function fields(out,theme,items,width,meter,columns)
	local parts,w,h={},0,theme.step
	for i,text in ipairs(items) do
		local lines=theme:wrap(text,width,"body",i%2==1 and C.label or C.value)
		if #lines~=1 then w=width+1 break end
		parts[i]=lines[1]
		w=w+parts[i].w+10
		h=max(h,parts[i].h)
	end
	if w>width or (#items==4 and max(parts[1].w+parts[2].w,parts[3].w+parts[4].w)+22>width/2) then
		if #items==4 then
			fields(out,theme,{items[1],items[2]},width)
			fields(out,theme,{items[3],items[4]},width)
		else addLines(out,theme,table.concat(items,"   "),width) end
	else
		if columns then Bar.reserveText(columns,parts[1].w,parts[2].w) end
		out[#out+1]={cells=parts,meter=meter,columns=columns,w=width,h=h}
	end
end
local function attack(out,theme,a,width,full)
	local rates=theme:wrap(a.rates,width,"note",C.value)[1]
	local available=width-rates.w-12
	local names={}
	addLines(names,theme,a.name,available,{note=true,color=C.gold,limit=not full and 1 or nil})
	if names.more then out.more=true end
	for i,name in ipairs(names) do
		if i==1 then
			out[#out+1]={attack=true,cells={name,rates},w=width,h=max(name.h,rates.h)+4}
		else out[#out+1]=name end
	end
end

-- Fold whole resistance entries. Keep numbers and their damage type together.
local function resistances(out,theme,opt,width,full)
	local text="#GOLD#"..opt.label.."#LAST#"
	local entries=full and opt.allRes or opt.resists
	for i,v in ipairs(entries) do
		local nextText=text..(i>1 and "   " or "")..v
		local rest=#entries-i
		local suffix=rest>0 and ("   +%d"):format(rest) or ""
		if #theme:wrap(nextText..(full and "" or suffix),width,"note",C.label)>1 then
			if not full then
				text=text..("   +%d"):format(rest+1)
				out.more=true
				break
			end
			addLines(out,theme,text,width,{color=C.label,role="note"})
			text=v
		else text=nextText end
	end
	addLines(out,theme,text,width,{color=C.label,role="note"})
end

local function vital(out,theme,m,width,columns)
	fields(out,theme,{m.name,m.tail},width,m,columns)
	if not m.loss then return end
	local row=out[#out]
	if not row.cells then return end
	local text=m.estimate or ""
	if m.loss.kill then text=m.loss.kill.."  "..text end
	if text~="" then row.estimate=theme:wrap(text,width,"note",{255,243,215},true)[1] end
	local value=row.cells[2]
	local est=row.estimate
	row.stacked=est and value.w+est.w+26>width-max(columns.label+9,floor(width*.23))
	row.h=(row.stacked and (value.h+est.h) or max(value.h,est and est.h or 0))+10
end

local function makeGroup(theme,part,width,full,multi,pile)
	local meta=part.oh_tip or {}
	local isItem=meta.kind=="item"
	local ts=not full and meta.summary or part
	local lines=ts:toString():toTString():extractLines(true)
	local title=meta.title
	local skip=ts==part and meta.skip or nil
	if not title and lines[1] and plain(lines[1])~="" and (#lines>1 or #plain(lines[1])<=42) then
		title=lines[1]
		skip=1
	end
	local head,body={},{}
	if title then
		addLines(head,theme,title,width-22,{title=true,color=meta.color,limit=2})
		if head.more then
			-- Keep very long names readable in the scrollable body as well.
			head={head[1],head[2]}
			if full then addLines(body,theme,title,width,{center=true,color=meta.color or C.gold})
			else body.more=true end
		end
	end
	if pile and isItem and not full then
		-- Keep every item name visible alongside the unit and terrain on a
		-- crowded tile. Adjacent items share the comparison shortcut.
		local first=meta.firstAffix or 1
		for i=first,min(#lines,first+1) do
			if plain(lines[i])~="" then
				addLines(body,theme,lines[i],width,{center=true,color=meta.firstAffix and C.magic or C.label,limit=1})
			end
		end
		body.more=true
		return head,body,meta.color
	end
	local limit=not full and not meta.kind and (multi and 2 or 3)
	local vitals,hasIcons={},false
	local start=#body
	for i,t in ipairs(lines) do
		local opt=ts==part and meta.rows and meta.rows[i] or {}
		-- Unit shortcuts share the footer with the expanded-view hint.
		local str=plain(t)
		if i~=skip and (full or not opt.detail) then
			if str=="---" or str=="" then rule(body)
			elseif opt.shortcut then body.shortcut=meta.shortcut
			elseif opt.attack then attack(body,theme,opt.attack,width,full)
			elseif opt.resists then resistances(body,theme,opt,width,full)
			elseif opt.meter then vital(body,theme,opt.meter,width,vitals)
			elseif opt.icons then
				if not hasIcons then rule(body) hasIcons=true end
				Ailments.append(body,theme,opt,width,full)
			elseif opt.cells then fields(body,theme,opt.cells,width)
			else
				if opt.section then rule(body) end
				local txt=not full and opt.short or opt.text or t
				if isItem then
					local affix=not full and meta.firstAffix and i>=meta.firstAffix and i<=meta.lastAffix
					local note=meta.compareHint and i==#lines
					opt={center=#str<=94,note=note,color=not note and (affix and C.magic or C.label) or nil}
				end
				addLines(body,theme,txt,width,opt)
			end
		elseif i~=skip and opt.detail then body.more=true end
		if limit and #body>start+limit then
			while #body>start+limit do table.remove(body) end
			body.more=true
			break
		end
	end
	if body.shortcut then body.more=true end
	if not full and meta.prose then
		rule(body)
		local prose=meta.prose
		if meta.kind=="effect" and type(prose)=="string" then
			local _,stop=prose:find("。",1,true)
			if not stop then _,stop=prose:find("[.!?]%s") end
			if stop then prose=prose:sub(1,stop) end
		end
		addLines(body,theme,prose,width,{limit=meta.kind=="effect" and 2 or 3})
	end
	if body[#body] and body[#body].rule then table.remove(body) end
	if ts~=part then body.more=true end
	return head,body,meta.color
end

local function height(rows)
	local n=0
	for _,r in ipairs(rows) do r.y=n n=n+r.h end
	return n
end
function Layout.build(theme,parts,full,maxWidth,bound,locked)
	local pad=14
	local width=maxWidth-2*pad-6
	local self={theme=theme,rows={},head={},foot={},full=full,pad=pad}
	local wanted,items=0,0
	for _,part in ipairs(parts) do if part.oh_tip and part.oh_tip.kind=="item" then items=items+1 end end
	for _,part in ipairs(parts) do
		local head,body,color=makeGroup(theme,part,width,full,#parts>1,items>1)
		if #head+#body>0 then
			if #self.head==0 and #self.rows==0 then
				self.head=head
				self.tint=color
			else
				rule(self.rows)
				for _,row in ipairs(head) do self.rows[#self.rows+1]=row end
			end
			for _,row in ipairs(body) do self.rows[#self.rows+1]=row end
			if body.more then self.more=true end
			self.shortcut=self.shortcut or body.shortcut
		end
	end
	if #self.rows+#self.head==0 then return end
	self.total=height(self.rows)
	local headHeight=height(self.head)
	self.top=#self.head>0 and headHeight+19 or 11
	local available=max(1,bound-self.top-11)
	if self.total>available then self.more=true end
	local function footer(text)
		addLines(self.foot,theme,text,width,{note=true})
	end
	if full or self.more then
		local hint=full and L("Release Alt to collapse","松开 Alt 收起") or L("Hold Alt for details","按住 Alt 展开详情")
		if self.shortcut then hint=hint.."    ·    "..self.shortcut end
		if items>1 then hint=hint..L("    ·    %d items","    ·    %d 件物品"):format(items) end
		footer(hint)
	end
	if locked then footer(L("Locked","已锁定")) end
	local function viewHeight()
		self.bottom=#self.foot>0 and height(self.foot)+16 or 11
		return max(1,bound-self.top-self.bottom)
	end
	local room=viewHeight()
	if full and self.total>room then
		self.foot={}
		footer(L("Release Alt to collapse    ·    Wheel / PgUp / PgDn","松开 Alt 收起    ·    滚轮 / PgUp / PgDn 翻页"))
		if locked then footer(L("Locked","已锁定")) end
		room=viewHeight()
	end
	self.view=min(room,self.total)
	if not full and self.view<self.total then
		for _,row in ipairs(self.rows) do
			if row.y+row.h>room then self.view=row.y break end
		end
	end
	self.scroll=full and max(0,self.total-self.view) or 0
	for _,block in ipairs{self.head,self.rows,self.foot} do
		for _,row in ipairs(block) do wanted=max(wanted,row.w+(block==self.head and 22 or 0)) end
	end
	self.w=min(maxWidth,max(154,wanted+2*pad+6))
	self.h=self.top+self.view+self.bottom
	return self
end

local function rect(s,x,y,w,h,c)
	if w>0 and h>0 then s:erase(c[1],c[2],c[3],255,x,y,w,h) end
end
local function mix(a,b,k)
	return {a[1]+(b[1]-a[1])*k,a[2]+(b[2]-a[2])*k,a[3]+(b[3]-a[3])*k}
end
local function diamond(s,x,y,r,c)
	for i=-r,r do local n=r-math.abs(i) rect(s,x-n,y+i,n*2+1,1,c) end
end
local function divider(s,w,y,c)
	local cx=floor(w/2)
	local half=cx-26
	for i=0,15 do
		local a,b=floor(half*i/16),floor(half*(i+1)/16)
		local col=mix(c,C.bg,i/16)
		rect(s,cx+7+a,y,b-a,1,col)
		rect(s,cx-6-b,y,b-a,1,col)
	end
	diamond(s,cx,y,3,c)
	diamond(s,cx,y,1,C.bg)
end
local function frame(s,w,h,tint)
	local rim=tint and mix(C.bronze,tint,.44) or C.bronze
	local dark,shine=mix(rim,C.bg,.58),mix(rim,{250,223,172},.42)
	for i,c in ipairs{{2,2,2},rim,dark,{3,3,2},dark} do
		local n=i-1
		rect(s,n,n,w-n*2,1,c) rect(s,n,h-i,w-n*2,1,c)
		rect(s,n,n,1,h-n*2,c) rect(s,w-i,n,1,h-n*2,c)
	end
	for _,dx in ipairs{1,-1} do for _,dy in ipairs{1,-1} do
		local x,y=dx>0 and 4 or w-5,dy>0 and 4 or h-5
		for i=0,17 do
			local color=mix(shine,dark,i/17)
			rect(s,x+dx*i,y,1,1,color)
			rect(s,x,y+dy*i,1,1,color)
			if i<6 then rect(s,x+dx*i,y+dy*(5-i),1,1,rim) end
		end
		diamond(s,x,y,2,shine)
		diamond(s,x,y,1,dark)
	end end
end
function Layout.paint(self,offset)
	local w,h,t=self.w,self.h,self.theme
	local s=core.display.newSurface(w,h)
	s:erase(8,8,7,255)
	local left=self.pad
	local inner=w-2*left-6
	local function draw(row,x,y)
		if row.rule then divider(s,w,y+6,C.line)
		elseif row.icons then Ailments.draw(s,t,row,x,y)
		elseif row.meter and row.meter.loss then
			local m,label,value,est=row.meter,row.cells[1],row.cells[2],row.estimate
			local start=max(row.columns.label+9,floor(inner*.23))
			local track=inner-start
			Bar.paint(s,x+start,y+2,track,row.h-4,m.ratio,m.kind,true,m.loss,m.max)
			t:draw(s,label,x,y+floor((row.h-label.h)/2))
			t:draw(s,value,x+start+7,y+(row.stacked and 5 or floor((row.h-value.h)/2)),true)
			if est then t:draw(s,est,x+inner-est.w-7,y+(row.stacked and 5+value.h or floor((row.h-est.h)/2)),true) end
		elseif row.cells then
			local cols=row.cells
			local cw=#cols==4 and floor((inner-22)/2) or inner
			for i,v in ipairs(cols) do
				local px=x+(i>2 and cw+22 or 0)+(i%2==0 and cw-v.w or 0)
				t:draw(s,v,px,y+floor((row.h-v.h)/2))
			end
			if row.meter then
				local label=row.columns and row.columns.label or cols[1].w
				local value=row.columns and row.columns.value or cols[2].w
				local start=max(label+9,floor(inner*.23))
				Bar.paint(s,x+start,y+floor((row.h-12)/2),inner-start-value-9,12,row.meter.ratio,row.meter.kind,true)
			end
		else t:draw(s,row,row.center and floor((w-row.w)/2) or x,y) end
	end
	for _,row in ipairs(self.rows) do
		if row.y+row.h>offset and row.y<offset+self.view then draw(row,left,self.top+row.y-offset) end
	end
	rect(s,0,0,w,self.top,C.bg)
	rect(s,0,h-self.bottom,w,self.bottom,C.bg)
	if #self.head>0 then
		local hue=self.tint and mix(C.head,self.tint,.09) or C.head
		local edge=self.tint and mix(C.bronze,self.tint,.42) or C.bronze
		for y=4,self.top-7 do rect(s,4,y,w-8,1,mix(hue,C.bg,math.abs((y-4)/(self.top-10)-.43)*.86)) end
		for _,row in ipairs(self.head) do draw(row,left,8+row.y) end
		for _,x in ipairs{14,w-15} do
			diamond(s,x,floor(self.top/2),3,edge)
			diamond(s,x,floor(self.top/2),1,C.bg)
		end
		divider(s,w,self.top-6,edge)
	end
	if #self.foot>0 then
		divider(s,w,h-self.bottom+4,C.line)
		for _,row in ipairs(self.foot) do draw(row,left,h-self.bottom+8+row.y) end
	end
	if self.scroll>0 then
		local thumb=min(self.view,max(14,floor(self.view*self.view/self.total)))
		rect(s,w-12,self.top,3,self.view,C.line)
		rect(s,w-12,self.top+floor(offset*(self.view-thumb)/self.scroll),3,thumb,C.gold)
	end
	frame(s,w,h,self.tint)
	if self.tex then s:updateTexture(self.tex)
	else self.tex,self.tw,self.th=s:glTexture() end
	self.offset=offset
end
return Layout
