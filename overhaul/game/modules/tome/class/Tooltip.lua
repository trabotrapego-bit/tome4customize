-- ToME - Tales of Maj'Eyal
-- Copyright (C) 2009 - 2019 Nicolas Casalini
--
-- This program is free software: you can redistribute it and/or modify
-- it under the terms of the GNU General Public License as published by
-- the Free Software Foundation, either version 3 of the License, or
-- (at your option) any later version.
--
-- This program is distributed in the hope that it will be useful,
-- but WITHOUT ANY WARRANTY; without even the implied warranty of
-- MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
-- GNU General Public License for more details.
--
-- You should have received a copy of the GNU General Public License
-- along with this program.  If not, see <http://www.gnu.org/licenses/>.
--
-- Nicolas Casalini "DarkGod"
-- darkgod@te4.org

require "engine.class"
local Tooltip = require "engine.Tooltip"
local Map = require "engine.Map"

module(..., package.seeall, class.inherit(Tooltip))

local Theme=require "mod.class.tooltip.Theme"
local Layout=require "mod.class.tooltip.Layout"
local Preview=require "mod.class.combat.CombatPreview"
local Key=require "engine.Key"

tooltip_bound_y2 = function() return game.uiset.map_h_stop_tooltip or game.h end

function _M:erase()
	Tooltip.erase(self)
	self.old_text,self.old_ttmx,self.old_ttmy=nil,nil,nil
	self.parts,self.card,self.identity,self.signature,self.views=nil,nil,nil,nil,nil
	self.map_view,self.last_extra,self.oh_unit,self.oh_viewer=nil,nil,nil,nil
	self.expanded=false
	self.anchor=nil
	self.add_map_str=nil
	self.container.scrollbar.pos,self.container.scrollbar.max=0,0
	self.container.scroll_inertia=0
end

local function bounds(self)
	local scale=(config.settings.font_scale or 100)/100
	local width=math.min(game.w,math.floor(math.max(348,math.min(game.w*.30,468))*scale))
	return width,math.max(1,self:tooltip_bound_y2()),scale
end

function _M:layout(reset)
	if not self.parts then return end
	local w,h,scale=bounds(self)
	if not self.theme or self.theme.scale~=scale then self.theme=Theme.new(scale,self.font) end
	self.layout_w,self.layout_h,self.was_locked=w,h,self.locked
	local key=self.expanded and "detail" or "brief"
	local card=self.views[key] or Layout.build(self.theme,self.parts,self.expanded,w,h,self.locked)
	if not card then self:erase() return end
	self.views[key]=card
	self.card=card
	self.w,self.h,self.uis_h=card.w,card.h,card.total
	self.empty=false
	local ct=self.container
	ct.uis_h=card.total
	ct:resize(card.w,card.view,card.w,card.view)
	ct.scrollbar.max=card.scroll
	ct.scrollbar.pos=reset and 0 or util.bound(ct.scrollbar.pos,0,card.scroll)
	ct.scroll_inertia=0
end

-- Keep the original string/tstring contracts, including add-on widgets and
-- mixed map stacks. A new table for the same hover does not imply a new target.
function _M:set(str,...)
	if self.locked then return end
	if type(str)=="string" and ... then str=str:format(...) end
	local parts,keys,signatures={},{},{}
	local function push(part)
		if not part then return end
		if type(part)~="table" then part=tostring(part):toTString() end
		if part.is_tstring then
			local ts=part:toString()
			if not ts:find("%S") then return end
			local meta=part.oh_tip or {}
			keys[#keys+1]=meta.id or ts
			if meta.title then ts=ts.."\29"..meta.title:toString() end
			if meta.summary then ts=ts.."\29"..meta.summary:toString() end
			signatures[#signatures+1]=ts
			parts[#parts+1]=part
		elseif part.display and part.w then
			parts.legacy=true
			parts[#parts+1]=part
		else for _,v in ipairs(part) do push(v) end end
	end
	push(str)
	if self.map_view then push(self.add_map_str) end
	if #parts==0 then self:erase() return end
	if parts.legacy then
		local extra=self.add_map_str
		self.add_map_str=nil
		self.parts,self.card,self.signature=nil,nil,nil
		Tooltip.set(self,parts)
		self.add_map_str=extra
		return
	end
	local anchor=self.anchor or {}
	local id=anchor.id or table.concat(keys,"\31")
	if self.map_view then id=self.map_view..":"..id end
	local changed=self.identity~=id
	local signature=table.concat(signatures,"\30")
	if not changed and self.signature==signature and self.card then return end
	self.expanded=core.key.modState("alt")
	self.identity,self.signature,self.parts=id,signature,parts
	self.views={}
	self:layout(changed)
end

function _M:active()
	return game.tooltip==self and game.tooltip_x and not self.empty and self.card
		and not self.inhibited and not game.uiset.no_ui
end
function _M:scrollBy(delta)
	local bar=self.container.scrollbar
	bar.pos=util.bound(bar.pos+delta,0,bar.max)
end
-- Sample SDL's modifier state even when the pointer does not move. This
-- also handles both Alt keys, lost key-up events and opening a new dialog.
function _M:syncDetails()
	local held=core.key.modState("alt")
	if held~=self.expanded then
		self.expanded=held
		self:layout(true)
	end
end
function _M:handleKey(sym,ctrl,shift,alt,meta,unicode,isup)
	if not self:active() or unicode then return end
	self:syncDetails()
	if sym==Key._LALT or sym==Key._RALT then return true end
	if shift or meta then return end
	if self.expanded and self.card.scroll>0 and (sym==Key._PAGEUP or sym==Key._PAGEDOWN) then
		if not isup then self:scrollBy(sym==Key._PAGEUP and -self.card.view or self.card.view) end
		return true
	end
end
function _M:handleWheel(button,isup)
	if (button~="wheelup" and button~="wheeldown") or not self:active() then return end
	self:syncDetails()
	if not self.expanded or self.card.scroll==0 then return end
	-- SDL sends a down/up pair for a single wheel notch.
	if isup then
		-- Count rendered lines, including mixed fonts of different heights.
		-- A group divider does not consume one of the three lines.
		local rows=self.card.rows
		local bar=self.container.scrollbar
		local down=button=="wheeldown"
		local first,last,inc=1,#rows,1
		if not down then first,last,inc=#rows,1,-1 end
		local n=0
		for i=first,last,inc do
			local r=rows[i]
			if not r.rule and (r.y-bar.pos)*inc>0 then
				n=n+1
				if n==3 then bar.pos=math.min(r.y,bar.max) return true end
			end
		end
		bar.pos=down and bar.max or 0
	end
	return true
end

function _M:toScreen(x,y,frames)
	if self.empty or self.inhibited then return end
	if not self.card then
		self.pingpong_last=math.huge
		return Tooltip.toScreen(self,x,y,frames)
	end
	local w,h,scale=bounds(self)
	if self.layout_w~=w or self.layout_h~=h or self.theme.scale~=scale or self.was_locked~=self.locked then
		self.views={}
		self:layout(false)
	end
	self:syncDetails()
	local a=self.anchor
	if self.locked then x,y=self.last_display_x,self.last_display_y
	elseif a then
		x,y=a.x,a.y
		if a.left then x=a.left-self.w end
		if a.up then y=y-self.h end
		if self.map_view then
			local mx,my=core.mouse.get()
			if a.atEdge then x=(mx>game.w-self.w and my>h-self.h) and Map.display_x or game.w end
		end
	end
	x=math.max(0,math.min(game.w-self.w,math.floor(x)))
	y=math.max(0,math.min(h-self.h,math.floor(y)))
	self.last_display_x,self.last_display_y=x,y
	local card=self.card
	local ct=self.container
	if ct.scroll_inertia~=0 then
		self:scrollBy(ct.scroll_inertia)
		ct.scroll_inertia=ct.scroll_inertia>0 and math.max(0,ct.scroll_inertia-1) or math.min(0,ct.scroll_inertia+1)
	end
	local pos=math.floor(util.bound(ct.scrollbar.pos,0,card.scroll))
	if card.offset~=pos then Layout.paint(card,pos) end
	core.display.glPush()
	core.display.glIdentity()
	core.display.drawQuad(x+2,y+3,self.w,self.h,0,0,0,105)
	card.tex:toScreenFull(x,y,self.w,self.h,card.tw,card.th)
	core.display.glPop()
end

function _M:displayAtMap(tmx,tmy,mx,my,text,force,frames,extra)
	if not self.locked then
		if not mx then mx,my=game.level.map:getTileToScreen(tmx,tmy) end
		extra=type(extra)=="table" and extra or {}
		local was_map=self.map_view
		self.anchor={x=mx,y=my,up=extra.up,left=extra.left,id=extra.id,atEdge=my==game.h and (mx==game.w or mx==Map.display_x)}
		self.map_view=nil
		if text==nil and game.level and game.player then
			local map=game.level.map
			local a=map.seens(tmx,tmy) and map(tmx,tmy,Map.ACTOR)
			local p=game.player
			local skill=Preview.aimed()
			local rev=a and a.oh_ui_rev
			self.map_view=tostring(tmx).."/"..tostring(tmy)
			if not was_map or self.oh_unit~=a or self.oh_viewer~=p or self.oh_skill~=skill or self.oh_rev~=rev or self.oh_view_rev~=p.oh_ui_rev or self.last_extra~=self.add_map_str then
				self.oh_unit,self.oh_viewer,self.oh_skill,self.oh_rev,self.oh_view_rev=a,p,skill,rev,p.oh_ui_rev
				self.last_extra=self.add_map_str
				force=true
			end
		elseif was_map or (extra.id and extra.id~=self.identity) then force=true end
	end
	return Tooltip.displayAtMap(self,tmx,tmy,mx,my,text,force,frames)
end

--- Gets the tooltips at the given map coord
function _M:getTooltipAtMap(tmx, tmy, mx, my)
	if self.locked then return nil end
	local tt = {}
	local seen = game.level.map.seens(tmx, tmy)
	local remember = game.level.map.remembers(tmx, tmy)
	
	local check = function(check_type, grouped)
		local to_add = game.level.map:checkEntity(tmx, tmy, check_type, "tooltip", game.level.map.actor_player, grouped)
		if to_add then 
			if type(to_add) == "string" then to_add = to_add:toTString() end
			if to_add.is_tstring then 
				tt[#tt+1] = to_add 
			else 
				table.append(tt, to_add) 
			end
		end
		return to_add
	end
	
	if seen or remember and not core.key.modState("ctrl") then
		check(Map.TRAP)
		if seen then check(Map.ACTOR) end
		-- Only expand a visible pile. Remembered tiles retain the original
		-- top-object/count disclosure and Ctrl visibility rules.
		if seen then
			local count=game.level.map:getObjectTotal(tmx,tmy)
			for i=1,count do check(Map.OBJECT+i-1,true) end
		else check(Map.OBJECT) end

		if seen then
			-- search for all projectiles (kludge! consider implementing like Objects)
				local to_add
				for uid, e in pairs(game.level.entities) do
					if e.__is_projectile and e.x == tmx and e.y == tmy then
						to_add = e:check("tooltip", tmx, tmy)
						if to_add then 
							if type(to_add) == "string" then to_add = to_add:toTString() end
							if to_add.is_tstring then 
								tt[#tt+1] = to_add 
							else 
								table.append(tt, to_add) 
							end
						end
					end
				end
		end
		
		check(Map.TERRAIN)
	end
	
	if #tt > 0 then
		return tt
	end
	return nil
end
