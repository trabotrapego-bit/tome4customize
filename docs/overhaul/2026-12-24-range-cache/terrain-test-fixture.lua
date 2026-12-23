-- fixture-shaped map with stock check methods (no synthetic target caching).
local function stockcheck(self,prop,...)
 if type(self[prop])=="function" then return self[prop](self,...) else return self[prop] end
end
local function stockblock(self)
 if self.door_opened then return true end
 return self.does_block_move
end
local grid_class={check=stockcheck, block_move=stockblock}
local mt={__index=grid_class}
local function grid(t) return setmetatable(t,mt) end
local floor=grid{}
local wall=grid{does_block_move=true}
local door=grid{door_opened="FLOOR"}
local glass=grid{does_block_move=true,pass_projectile=true}
local map={w=30,h=18,map={}}
function map:isBound(x,y) return x >= 0 and y >= 0 and x<self.w and y<self.h end
function map:checkEntity(x,y,pos,what,...)
 if not x or not y or x<0 or x>=self.w or y<0 or y>=self.h then return end
 local tile=self.map[x+y*self.w]
 local entity=tile and tile[pos]
 if entity then local p=entity:check(what,x,y,...); if p then return p end end
end
local function blocker(_,x,y)
 if not map:isBound(x,y) then return true end
 local b=map:checkEntity(x,y,1,"block_move") or false
 if b then if not (map:checkEntity(x,y,1,"pass_projectile") or false) then return true end end
end
for y=0,map.h-1 do for x=0,map.w-1 do
 map.map[x+y*map.w]={[1]=(x==0 or y==0 or x==map.w-1 or y==map.h-1 or (x==10 and y%4~=0)) and wall or x==20 and (y%3==0 and door or glass) or floor}
end end
local function collect(enable,x,y,r)
 local g={[3]={[0]=true},[0]={[5]=true}}
 local function addGrid(x,y)
  if not g[x] then g[x]={} end; g[x][y]=true
 end
 if not enable or not terrain.collect(fov,map,grid_class,stockcheck,stockblock,1,x,y,r,blocker,addGrid) then
  fov.calc_circle(x,y,map.w,map.h,r,blocker,function(_,px,py) addGrid(px,py) end,nil)
 end
 return g
end
local function sig(g)
 local t={}
 for x, ys in pairs(g) do t[#t+1]=x..":"
  for y in pairs(ys) do t[#t+1]=y end
 end
 return table.concat(t,",")
end
local cases=0
for shape=0,7 do
 fov.set_vision_shape_base(shape)
 for algo=0,(shape==7 and 0 or 1) do
  print("shape ",shape," algo ",algo)
  fov.set_algorithm_base(algo)
  for _,p in ipairs{{0,0},{4,4},{10,7},{12,12},{20,9},{29,17}} do
   for r=2,12 do
    local expected=sig(collect(false,p[1],p[2],r))
    assert(expected==sig(collect(true,p[1],p[2],r)),"miss")
    assert(expected==sig(collect(true,p[1],p[2],r)),"hit")
    cases=cases+1
   end
  end
 end
end
-- Direct mutation, including changing the same grid object with no revision.
fov.set_vision_shape_base(0); fov.set_algorithm_base(0)
local function both(x,y,r)
 assert(sig(collect(true,x,y,r))==sig(collect(false,x,y,r)))
end
for i=1,3 do both(12,10,5) end
wall.does_block_move=false
both(12,10,5); both(12,10,5)
wall.does_block_move=true
both(12,10,5)
map.map[12+11*map.w][1]=door
both(12,10,5); both(12,10,5)
door.door_opened=false
both(12,10,5); both(12,10,5)
door.door_opened="FLOOR"
local calls=0
map.map[12+11*map.w][1]=grid{block_move=function(self,x,y) calls=calls+1; return true end}
local old=sig(collect(false,12,10,5)); local oldcalls=calls
for i=1,2 do calls=0; assert(old==sig(collect(true,12,10,5))); assert(calls==oldcalls) end
map.map[12+11*map.w][1]=floor
print("terrain cases",cases,"stats",terrain.stats(),"custom calls",oldcalls)
local function measure(enable,n,reuse,r)
 collectgarbage()
 local t=os.clock()
 for i=1,n do
  local k=math.floor((i-1)/reuse)
  collect(enable,4+k%22,4+math.floor(k/22)%10,r)
 end
 print("terrain_timing",enable,reuse,r,(os.clock()-t)*1000)
end
for _,r in ipairs{3,6,10} do for _,reuse in ipairs{1,2,3,6} do for pass=1,3 do
 measure(pass%2==0,3000,reuse,r)
 measure(pass%2~=0,3000,reuse,r)
end end end
