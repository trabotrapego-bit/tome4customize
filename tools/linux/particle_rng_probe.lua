-- Executed by smoke.py in a separate new-game profile.
local function draw()
  return {rng.range(1,1000000),rng.float(-50,50),rng.normalFloat(1,2),
          rng.normalFloat(3,4),rng.percent(37),rng.dice(2,20)}
end
local seed=50127
local expected={}
rng.seed(seed)
for i=1,128 do expected[i]=draw() end
local function check(label)
  for i=1,#expected do
    local got=draw()
    for j=1,#got do
      assert(got[j]==expected[i][j], label..': gameplay RNG diverged at '..i..'/'..j)
    end
  end
end
rng.seed(seed)
local a,b,c=core.particles.visualCall(function()
  rng.seed(934)
  rng.normalFloat(1,1)
  for i=1,1024 do rng.range(1,100) end
  return core.particles.visualCall(function() return 7,nil,9 end)
end)
assert(a==7 and b==nil and c==9,'visual protected call changed results')
local ok,err=pcall(core.particles.visualCall,function()
  rng.seed(87)
  rng.normalFloat(1,1)
  error('expected visual scope fault')
end)
assert(not ok and string.find(err,'expected visual scope fault',1,true),'visual error did not propagate')
check('nested/error visual calls')
print('[OH RNG] nested visual and error restoration PASS')

local function setup()
local m=game.level.map
local density=config.settings.particles_density
local systems={}
-- Force cancellation while every worker is prevented from draining its
-- producer queue. Keep Lua GC stopped until the lifetime locks are released.
local queued=core.particles.fixturePending and core.particles.fixturePending()
if queued then
  rng.seed(seed)
  local Particles=require "engine.Particles"
  local before,after
  collectgarbage("stop")
  core.particles.fixtureCall(function()
    local _,n=core.particles.fixturePending()
    before=n
    for i=1,128 do
      local e=Particles.new("bolt_light",1,{})
      e.ps:shift(1,1) -- pending initialization has no positions to shift
      e:dieDisplay()
    end
    local _,n2=core.particles.fixturePending()
    after=n2
    assert(after==before+128,"pending nodes not published")
  end)
  collectgarbage("restart")
  collectgarbage("collect")
  check("pending cancellation draws")
  print("[OH RNG] pending cancellation queued PASS",before,after)
end
rng.seed(seed)
for i=1,12 do
  systems[#systems+1]={kind='ward', emitter=m:particleEmitter(game.player.x,game.player.y,1,'ward',{})}
  systems[#systems+1]={kind='bolt_light', emitter=m:particleEmitter(game.player.x,game.player.y,1,'bolt_light',{})}
  systems[#systems+1]={kind='teleport', emitter=m:particleEmitter(game.player.x,game.player.y,1,'teleport',{})}
end
-- ward's Lua chunk performs two top-level random draws on the main thread.
-- bolt_light has the packed callback; teleport uses the native generator.
check('36 real emitter definitions')
print('[OH RNG] real emitter definitions PASS',density)
local started=core.game.getTime()
local probes=0
local seen={ward=0,bolt_light=0,teleport=0}
local function probe()
  rng.seed(seed)
  core.game.sleep(20)
  check('concurrent workers')
  probes=probes+1
  for _,v in ipairs(systems) do
    local init,packed,n,slots
    if v.emitter.ps then init,packed,n,slots=v.emitter.ps:stats() end
    if init and n>0 then
      if v.kind=='bolt_light' then
        assert(packed and slots==math.max(1,math.floor(180*density/100)),'packed density mismatch')
      else assert(not packed,'unexpected packed path') end
      if not v.seen then v.seen=true; seen[v.kind]=seen[v.kind]+1 end
    end
  end
  if probes==1 or probes%10==0 then
    print('[OH RNG] worker progress',density,probes,seen.ward,seen.bolt_light,seen.teleport)
  end
  if seen.ward==12 and seen.bolt_light==12 and seen.teleport==12 then
    if queued then
      local _,pending=core.particles.fixturePending()
      assert(pending<128,'cancelled queue not drained')
      print('[OH RNG] pending cancellation drained PASS',pending)
    end
    print('[OH RNG] worker paths PASS',density,probes,seen.ward,seen.bolt_light,seen.teleport)
    for _,v in ipairs(systems) do
      m:removeParticleEmitter(v.emitter)
      v.emitter:dieDisplay()
    end
    game:onTickEnd(function() game:saveGame() savefile_pipe:forceWait() core.game.exit_engine() end)
  elseif core.game.getTime()-started>60000 then error('visual worker probe timeout')
  else
    -- A one-shot teleport may expire while a first frame loads assets.
    -- Recreate only a missed one-shot, outside the sequence-check scope.
    if probes%10==0 then
      for _,v in ipairs(systems) do
        if v.kind=='teleport' and not v.seen and (not v.emitter.ps or not v.emitter.ps:isAlive()) then
          m:removeParticleEmitter(v.emitter); v.emitter:dieDisplay()
          v.emitter=m:particleEmitter(game.player.x,game.player.y,1,'teleport',{})
        end
      end
    end
    game:onTickEnd(probe)
  end
end
game:onTickEnd(probe)
end
game:onTickEnd(setup)
