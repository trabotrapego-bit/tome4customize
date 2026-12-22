"""Two indexed rings and a free slot, with synthetic gear and real projection code."""
import subprocess
import verify_ai as qa
from build_ai import ROOT,WORK
from growth import compact_fitting,fitting_rows,prediction,offers


def check():
    p=dict(gear=[],load=90,maxLoad=111,minStr=1,rawStr=12,capacityBonus=20,
           loadDetail=dict(pack=89,worn=1,swap=0))
    def add(ref,index,worn,cap):
        p["gear"].append(dict(ref=ref,index=index,name="ring"+str(ref),worn=worn,location="FINGER" if worn else "INVEN",
            slot="FINGER",known=True,capacity=2,chest=not worn,weight=1,wearable=not worn,
            bonuses=dict(max_encumber=cap),subtype="ring"))
    add(3,1,False,0)
    add(1,1,True,20)
    free,=list(fitting_rows(p,{},3))
    assert free["position"]==2 and free["replace"]==0 and not free["auto"]
    add(2,2,True,0)
    assert not offers(p,{})[0]["wearable"]
    rows=list(fitting_rows(p,{},3))
    fit={"3:1":dict(maxLoad=91,changes={"maxLoad":[111,91]}),"3:2":dict(maxLoad=111,changes={})}
    p["load"]=91
    p["loadDetail"]["pack"]=90
    data=[prediction(p,r,True,fit) for r in rows]
    assert [(r["position"],r["replace"],r["forecast"]["overBy"]) for r in data]==[(1,1,1),(2,2,0)]
    assert all(r["forecast"]["retire"] is None for r in data)
    assert "shared" not in compact_fitting(dict(items=data))
    p["gear"][1]["known"]=False
    assert [r["position"] for r in fitting_rows(p,{},True)]==[2]
    script=qa.OUT/"rings.lua"
    script.write_text(r'''
-- The build's minilua omits these library functions. Let errors propagate
-- rather than masking a failed projection in this success-path test.
function tostring(x) return ""..x end
function pairs(a) return next,a,nil end
function ipairs(a)
    return function(t,i) i=i+1 if t[i]~=nil then return i,t[i] end end,a,0
end
function pcall(f,...) return true,f(...) end
math={abs=function(x) if x<0 then return -x else return x end end}
local actorMeta={}
function getmetatable(q) return actorMeta end
local F=assert(loadfile("overhaul/ai/lua/Fitting.lua"))()
local candidate={slot="FINGER",wielder={max_encumber=3}}
local items={{wielded={max_encumber=1}},{wielded={max_encumber=2}}}
local p={inven_def={FINGER={id=1}},inven={items,{candidate}},compute_vals={20,2,n=2},
         max_encumber=22,resources_def={},resists_cap={},movement_speed=1}
local function yes() return true end
items[1].isIdentified=yes
items[2].isIdentified=yes
function p:getInven(slot) if slot=="FINGER" then return self.inven[1] end end
function p:getMaxEncumbrance() return 90+self.max_encumber end
function p:removeTemporaryValue(k,id)
    self[k]=self[k]-self.compute_vals[id]
    self.compute_vals[id]=nil
end
function p:addTemporaryValue(k,v) self[k]=(self[k] or 0)+v end
local function zero() return 0 end
actorMeta.__index=function(_,k) if string.sub(k,1,6)=="combat" and k~="combat" and k~="combat_critical_power" or k=="getStat" then return zero end end
setmetatable(p,actorMeta)
local v={gear={{ref=3,known=true,wearable=true,capacity=2,slot="FINGER",inven=2,index=1}}}
local r=F.compare(p,v,true)
assert(r["3:1"].maxLoad==95 and r["3:2"].maxLoad==113)
assert(r["3:1"].changes.maxLoad[1]==112 and r["3:2"].changes.maxLoad[1]==112)
assert(p.max_encumber==22 and p.compute_vals[1]==20 and p.compute_vals[2]==2)
items[2]=nil
p.max_encumber=20
local free=F.compare(p,v,3)
assert(free["3:2"].maxLoad==113 and not free["3:1"] and not items[2])
assert(not next((F.compare(p,v,999))))
''',encoding="utf8")
    subprocess.run([WORK/"build/minilua.exe",script],cwd=ROOT,check=True)
    print("PASS ring positions, free slot, overload, hidden item and isolation")


if __name__=="__main__":
    qa.OUT.mkdir(parents=True)
    check()
