-- ToME4 Overhaul. GPL-3.0-or-later.
-- Presentation metadata is outside the numeric tstring array. Chat, codices,
-- comparison code and existing fixed panels still see their complete text.
local D={}
function D.effect(actor,id,title,allow_remove,displayName)
	local e,p=actor.tempeffect_def[id],actor.tmp[id]
	if not e or not p or e.hide then return end
	local desc=util.getval(e.long_desc,actor,p) or ""
	local sub=table.concat(table.ts(table.keys(e.subtype or {}),"effect subtype")," / ")
	local kind=_t(e.type)..(sub~="" and " / "..sub or "")
	if not title then
		local name=displayName or e.display_desc and e.display_desc(actor,p) or e.desc
		title=(e.status=="detrimental" and "#LIGHT_RED#" or "#LIGHT_GREEN#")..name
		if e.decrease>0 then title=title..(" (%d)"):format(math.max(0,p.dur+1)) end
		title=title.."#LAST#"
	end
	local text=("#GOLD#"..kind.."#WHITE#\n"..tostring(desc)):toTString()
	if p.save_string and p.amount_decreased and p.maximum and p.total_dur then
		text:add(true,("%s reduced the duration of this effect by %d turns, from %d to %d."):tformat(p.save_string,p.amount_decreased,p.maximum,p.total_dur))
	end
	if allow_remove then text:add(true,"---",true,_t"Right click to cancel early.") end
	local ts=("#{bold}#"..title.."#{normal}#\n"):toTString()
	ts:merge(text)
	ts.oh_tip={kind="effect",id="effect:"..actor.uid..":"..id,skip=1,title=title,
		summary=("#GOLD#"..kind.."#WHITE#"):toTString(),prose=desc}
	return ts
end

function D.talent(actor,t,title)
	local ts=actor:getTalentFullDescription(t)
	if ts.oh_tip then ts.oh_tip.title=title or t.name end
	return ts
end
return D
