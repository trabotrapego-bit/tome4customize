// Connect only to a dedicated test browser started with --remote-debugging-port=0.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
const boss=process.argv.includes('--boss')
const batch=process.argv.includes('--overnight')?process.argv[process.argv.indexOf('--overnight')+1]:null
if(batch)assert.match(batch,/^\d{8}-\d{6}$/)
const folder=batch?'.win/ai/overnight/'+batch+'/':boss?'.win/ai/ui-boss/':'.win/ai/'
const browser=batch?'.win/ai/ui-overnight/':folder+(boss?'':'ui-test/')
const port=fs.readFileSync(browser+'DevToolsActivePort','utf8').split(/\r?\n/)[0]
const pages=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json()
const hostPort=process.argv.includes('--port')?Number(process.argv[process.argv.indexOf('--port')+1]):17641
assert.ok(Number.isInteger(hostPort)&&hostPort>0&&hostPort<=65535)
const fieldOnly=batch&&process.argv.includes('--field-only')
const branches=batch&&process.argv.includes('--branches-only')
const target=batch?pathToFileURL(folder+(branches?'BRANCHES.html':fieldOnly?'FIELD.html':'REPORT.html')).href:'http://127.0.0.1:'+hostPort+'/'
const page=pages.find(p=>p.url===target)
assert(page,'Open '+target)
const ws=new WebSocket(page.webSocketDebuggerUrl)
await new Promise((r,e)=>{ws.onopen=r;ws.onerror=e})
let i=0
const pending=new Map(), errors=[]
ws.onmessage=ev=>{
 const m=JSON.parse(ev.data)
 if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.exception?.description)
 if(m.id)pending.get(m.id)?.(m)
}
function send(method,params={}){
 return new Promise((r,e)=>{
  const id=++i
  pending.set(id,m=>{pending.delete(id);m.error?e(m.error):r(m.result)})
  ws.send(JSON.stringify({id,method,params}))
 })
}
const run=async expression=>(await send('Runtime.evaluate',{expression,returnByValue:true})).result.value
const wait=ms=>new Promise(r=>setTimeout(r,ms))
const size=(width,height)=>send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false})
async function capture(name){
 const r=await send('Page.captureScreenshot')
 fs.writeFileSync(folder+name+'.png',Buffer.from(r.data,'base64'))
}
async function verifyField(){
 assert.ok(await run('data.profiles.every((p,i)=>{$("hero").value=i;load();const t=p.totals;return $("range").textContent.includes("段间 "+fmt(t.between,2)+" 秒")&&Math.abs(t.times.wall+t.between-t.span)<.002*(1+p.routes.length)})'))
 await run('$("hero").value=0;load()')
 assert.ok(await run('role.stats.actions===frames.filter(x=>x[1]>0).length && !role.issues.length'))
 assert.ok(await run('$("filter").value="death";filter();results.length===(role.stats.deaths||0)'))
 if(await run('results.length>0')){
   assert.ok(await run('document.querySelector("#matches button").click();$("notes").textContent.includes("角色死亡")'))
 }
 if(await run('Boolean(role.stats.commandFaults||role.stats.commandInterruptions)')){
  assert.ok(await run('$("filter").value="interrupt";filter();results.length===(role.stats.commandFaults||0)+(role.stats.commandInterruptions||0)'))
  assert.ok(await run('document.querySelector("#matches button").click();$("notes").textContent.includes(results[0][1][3])'))
 }
 await capture('field')
 assert.ok(await run('data.profiles.every((p,i)=>{$("hero").value=i;load();if(!p.stats.weighedTransfers)return true;$("filter").value="equip";$("query").value="队友负重";filter();if(results.length!==p.stats.weighedTransfers)return false;document.querySelector("#matches button").click();return $("notes").textContent.includes("玩家负重")})'))
 await run('$("hero").value=0;load()')
 if(await run('Boolean(role.stats.shotChecks)')){
   assert.ok(await run('$("filter").value="aim";filter();results.length===role.stats.shotChecks'))
   assert.ok(await run('$("filter").value="redirect";filter();results.length===(role.stats.shotOther||0)'))
   if(await run('results.length>0'))assert.ok(await run('document.querySelector("#matches button").click();$("notes").textContent.includes("瞄准")'))
 }
 if(await run('Boolean(role.stats.movementAttempts)')){
   assert.ok(await run('$("filter").value="rule";$("query").value="未能移位";filter();results.length===(role.stats.movementBlocked||0)'))
   assert.ok(await run('$("query").value="到达落点";filter();results.length===role.stats.movementAttempts-(role.stats.movementBlocked||0)-(role.stats.movementOffTarget||0)'))
   await run('$("query").value=""')
 }
 assert.ok(await run('role.visits.length===document.querySelectorAll("#visits tbody tr").length'))
 assert.ok(await run('!role.visits.some(v=>v.entered&&v.inherited)||$("visits").textContent.includes("续档回访")'))
 if(await run('entries.some(([,e])=>e[6]?.changes?.max_life)')){
   assert.ok(await run('$("filter").value="equip";$("query").value="生命上限";filter();results.length>0'))
   assert.ok(await run('document.querySelector("#matches button").click();$("notes").textContent.includes("生命上限")&&$("notes").textContent.includes("实测")'))
   await run('$("query").value=""')
 }
 assert.ok(await run('(()=>{const b=document.querySelector("#visits button");if(!b)return false;b.click();return pos===+b.dataset.pos})()'))
 assert.ok(await run('$("filter").value="grow";filter();results.length>=(role.stats.allocationReceipts||0)'))
 if(await run('results.length>0'))assert.ok(await run('document.querySelector("#matches button").click();$("notes").textContent.length>0'))
 else assert.ok(await run('!document.querySelector("#matches button")&&$("matches").textContent.includes("未找到")'))
 assert.ok(await run('$("filter").value="all";filter();$("scrub").value=0;$("scrub").dispatchEvent(new Event("input"));pos===0'))
 await run('$("play").click()')
 await wait(480)
 assert.ok(await run('$("play").click();pos>0&&!timer'))
 assert.ok(await run('$("scrub").value=0;$("scrub").dispatchEvent(new Event("input"));$("next").click();pos===1'))
 assert.ok(await run('data.profiles.every((p,i)=>{$("hero").value=i;load();return role===p&&document.body.scrollWidth<=innerWidth&&role.receipts.every(v=>v.linked)&&(!p.routes.length||$("span-wall").textContent.includes(fmt(p.totals.span,3)))})'))
 assert.ok(await run('data.profiles.every((p,i)=>{$("hero").value=i;load();if(!p.routes.length)return true;$("since").value=p.routes.length-1;$("since").onchange();return $("span-wall").textContent.endsWith("段间 0.000 秒")})'))
 console.log('Verified field',await run('data.profiles.map(v=>[v.name,v.stats.actions,v.receipts.length])'))
}
try{
 await send('Runtime.enable')
 await size(1420,880)
 await send('Page.reload',{ignoreCache:true})
 await wait(1050)
 if(process.argv.includes('--transfers')){
   const before=await run('[live.rev,live.actions]')
   await run('document.querySelectorAll("nav button")[5].click()')
   await wait(450)
   await run('$("gear-kind").value="transfer";$("gear-kind").onchange()')
   const loaded='!dirty&&records.length>0&&records.every(e=>e.kind==="transfer")&&records.some(e=>e.data.loads)'
   for(let n=0;n<24&&!(await run(loaded));n++)await wait(150)
   assert.ok(await run(loaded),"missing transfer records")
   const content=await run('$("page").innerText')
   for(const term of ["转交队友","玩家负重","队友负重"])assert.ok(content.includes(term),term)
   if(await run('records.some(e=>e.data.loads?.receive)'))assert.ok(content.includes("←"))
   assert.deepEqual(await run('[live.rev,live.actions]'),before)
   await capture("transfers")
   console.log("Verified transfer filter",await run('[live.player.name,records.length,records.filter(e=>e.data.loads?.receive).length]'))
 }else if(process.argv.includes('--patrol')){
   const action=process.argv[process.argv.indexOf('--patrol')+1]
   assert.ok(["skip","fight"].includes(action))
   assert.ok(await run('!$("patrol-question").hidden&&!!live.dialog?.patrol&&$("patrol-name").textContent.includes(live.dialog.patrol.name)'))
   const before=await run('({rev:live.rev,name:live.dialog.patrol.name,run:live.run})')
   assert.ok(await run('!$("patrol-'+action+'").disabled'))
   await run('$("patrol-'+action+'").click()')
   for(let n=0;n<30;n++){
     await wait(250)
     if(await run('live.rev>'+before.rev+'&&!live.dialog?.patrol&&$("patrol-question").hidden'))break
   }
   assert.ok(await run('live.rev>'+before.rev+'&&!live.dialog?.patrol&&$("patrol-question").hidden'))
   console.log("Patrol",before.name,action,await run('[live.zone,live.phase,live.rev]'))
 }else if(branches){
   assert.ok(await run('data.every((r,i)=>{$("run").value=i;load();return r.steps.every((s,j)=>{show(j);return (s.audit?.confirmedCast!==false||$("outcome").textContent.includes("未确认施放"))&&(!s.attempts.some(x=>x.rejected==="skill-unconfirmed")||$("choices").textContent.includes("未确认施放"))})})'))
   assert.ok(await run('data.length>0&&data.every((r,i)=>{$("run").value=i;load();return r.steps.every((s,j)=>{show(j);return $("choices").children.length===s.attempts.length&&document.body.scrollWidth<=innerWidth&&(!mismatch(s)||$("outcome").classList.contains("bad"))})})'))
   assert.ok(await run('$("run").value=0;load();show(0);if(current.steps.length>1){$("next").click();$("previous").click()}index===0'))
   await run('load()')
   await capture('branches')
   console.log('Verified desktop branches',await run('[data.length,data.reduce((s,r)=>s+r.steps.length,0),$("outcome").textContent]'))
 }else if(fieldOnly)await verifyField()
 else if(batch){
  assert.equal(await run('document.querySelectorAll(".metric").length'),4)
  assert.ok(await run('filtered.length>0 && filtered.length===all.length'))
  assert.ok(await run('document.querySelectorAll("#packages a").length===data.snapshots.length'))
  await capture('overview')
  assert.ok(await run('document.querySelector("#hero").value="Archer";update();filtered.length>0 && filtered.every(x=>x.hero==="Archer")'))
  assert.ok(await run('document.querySelector("#version").value=data.ranking.revision;update();filtered.every(x=>x.d.revision===data.ranking.revision)'))
  assert.ok(await run('document.querySelector("#origin").href.endsWith("result.json")'))
  console.log("Offline dashboard verified",await run('data.history.length'),"batches")
  if(await run('Boolean(data.progress.campaign?.timings)')){
   assert.ok(await run('document.querySelectorAll("#legs tr").length===data.progress.campaign.timings.length+1'))
   const field=await run('document.querySelector("#field")?.href')
   const url=await run('document.querySelector("#voyage a").href')
   assert.equal(url,pathToFileURL(folder+'REPLAY.html').href)
   await send('Page.navigate',{url})
   await wait(500)
   assert.ok(await run('document.body.scrollWidth<=innerWidth && document.querySelectorAll("#queue button").length===clips.length'))
   if(await run('clips.some(c=>c.reason==="low-life"&&c.seq)')){
    assert.ok(await run('$("filter").value="low-life";filter();$("title").textContent.includes("低生命")&&Boolean(document.querySelector("#events article.now"))'))
    assert.ok(await run('document.querySelectorAll("#events .bad").length>0'))
    await size(1420,880)
    assert.ok(await run('$("center").click();document.querySelector("#events .now summary").click();document.querySelector("#events .now details").open'))
    await capture('replay')
   }
   console.log('Verified replay',await run('data.direct'),await run('data.matched'))
   if(fs.existsSync(folder+'FIELD.html')){
    assert.equal(field,pathToFileURL(folder+'FIELD.html').href)
    await send('Page.navigate',{url:field})
    await wait(700)
    await verifyField()
   }
  }
 }else if(process.argv.includes("--campaign")){
   const base="http://127.0.0.1:"+hostPort+"/"
   const current=await (await fetch(base+"api/status")).json()
   assert.ok(current.profile.startsWith("trial-ui-")&&current.phase==="ready")
   assert.ok(await run('!!live.campaign&&!$("voyage").hidden&&!$("voyage-start").disabled'))
   await run('$("voyage-route").click();$("voyage-mode").value="return";$("voyage-mode").onchange()')
   await capture("campaign")
   await run('$("voyage-start").click()')
   const until=async expr=>{
     for(let i=0;i<110;i++){if(await run(expr))return;await wait(175)}
     throw new Error("Timed out "+expr+" "+JSON.stringify(await run('[live?.phase,live?.campaign,$("alert").innerText]')))
   }
   await until('live.campaign.running')
   await run('document.querySelector("[data-cmd=manual]").click()')
   await until('!live.campaign.running')
   const a=await run('[live.actions,live.reason,live.campaign.result,live.campaign.error]')
   console.log("takeover",a)
   assert.equal(a[2],"manual")
   await until('live.show===true&&live.reason==="manual"')
   await wait(600)
   assert.equal(await run("live.actions"),a[0])
   const previous=await run('live.campaign.id')
   await run('$("show").click()')
   await until('!live.show')
   await run('if(live.zone==="wilderness"){$("voyage-route").click();$("voyage-point").selectedIndex=1;$("voyage-point").onchange();$("voyage-add").click();$("voyage-mode").value="arrive"}else{$("voyage-mode").value="return"};$("voyage-mode").onchange();$("voyage-start").click()')
   await until('live.campaign.id!=='+JSON.stringify(previous))
   await until('!live.campaign.running')
   console.log("resumed",await run('[live.zone,live.actions,live.campaign.result,live.campaign.error]'))
   assert.ok(await run('["complete","arrived"].includes(live.campaign.result)&&!$("voyage-replay").hidden'))
   await send("Page.navigate",{url:base+"api/replay"})
   await wait(1600)
   assert.ok(await run('role.name&&role.stats.actions>0&&role.sessions.length>=2&&$("notes").textContent.length>0&&document.body.scrollWidth<=innerWidth'))
   console.log("campaign replay",await run('[role.name,role.stats.actions,role.sessions.length,role.totals.gaps.length]'))
   await capture("campaign-replay")
 }else{
 for(let j=0;j<9;j++){
  await run('document.querySelectorAll("nav button")['+j+'].click()')
  await wait(380)
  const text=await run('[document.querySelector("h1").textContent,document.querySelector("#page").innerText.slice(0,80),document.querySelector("#alert").innerText,document.body.scrollWidth]')
  console.log(j,text.join(' ').replaceAll('\n',' '))
  if(!j&&process.argv.includes('--air')){
   assert.ok(await run('document.querySelector("#page").innerText.includes("水下呼吸生效")'))
   assert.ok(await run('resources({resources:{air:{current:89,max:100,regen:3,terrain:-10,suffocating:true}}}).includes("正在缺氧")'))
   assert.ok(await run('!resources({resources:{air:{current:100,max:100}}}).includes("呼吸")'))
  }
  if(j===5&&process.argv.includes("--fit")){
   for(let n=0;n<20&&!(await run('!!$("fit-choice")'));n++)await wait(150)
   assert.ok(await run('$("fit-choice").options.length>1&&$("fitting").innerText.includes("不计重")'))
   const before=await run('[live.rev,live.actions,$("fit-forecast").innerText]')
   const overload=await run('[...$("fit-choice").options].findIndex(o=>o.text.includes("超重"))')
   if(process.argv.includes("--fit-alert"))assert.ok(overload>=0)
   await run('$("fit-choice").selectedIndex='+ (overload>=0?overload:1) +';$("fit-choice").onchange();$("fitting").scrollIntoView()')
   await wait(320)
   if(overload>=0)assert.ok(await run('$("fit-forecast").innerText.includes("需决策")'))
   assert.ok(await run('$("fit-changes").innerText.includes("预计")'))
   assert.deepEqual(await run('[live.rev,live.actions]'),before.slice(0,2))
   await capture("fitting")
   if(process.argv.includes("--ring")){
    const index=await run('[...$("fit-choice").options].findIndex(o=>o.text.includes("第 1 槽"))')
    assert.ok(index>=0)
    await run('$("fit-choice").selectedIndex='+index+';$("fit-choice").onchange()')
    await wait(280)
    assert.ok(await run('$("fit-forecast").innerText.includes("空槽")&&$("fit-changes").innerText.includes("生命上限")&&$("fit-changes").innerText.includes("有效增伤")'))
    assert.deepEqual(await run('[live.rev,live.actions]'),before.slice(0,2))
    await capture("fitting-ring")
   }
   await run('window.scrollTo(0,0)')
  }
  if(j===5&&process.argv.includes("--recycle")){
   await run('$("gear-kind").value="replaced";$("gear-kind").onchange()')
   const seen='!dirty&&records.length>0&&records.every(e=>e.kind==="recycle"&&e.data.replacedBy)'
   for(let n=0;n<20&&!(await run(seen));n++)await wait(150)
   assert.ok(await run(seen),"missing recycling event")
   const details=await run('document.querySelector("#page").innerText')
   for(const term of ["装备转化","负重","金币 +",await run('records.find(e=>e.kind==="recycle"&&e.data.replacedBy).data.replacedBy')]){
    assert.ok(details.includes(term),term)
   }
   await capture("equipment-receipt")
   await run('$("gear-kind").value="recycle";$("gear-kind").onchange()')
   await wait(600)
   assert.ok(await run('!dirty&&records.length>0&&records.every(e=>e.kind==="recycle")'))
   await run('$("clear").click()')
   await wait(600)
   assert.ok(await run('!dirty&&$("gear-kind").value==="gear"&&records.some(e=>e.kind!=="recycle")'))
  }
  if(boss&&j===8){
   const panel=await run('document.querySelector("#page").innerText')
   for(const s of ['首领方案','弓箭手 · 控制与标记','最近规则','本场决策'])assert(panel.includes(s),s)
   await capture('tactics')
  }
  if([0,1,4].includes(j))await capture('desktop'+j)
 }
 if(boss){
  await run('document.querySelectorAll("nav button")[9].click()')
  await wait(750)
  assert.ok(await run('document.querySelectorAll("#t-list .t-entry").length')>=10)
  await run('document.getElementById("t-recovery").open=true; const life=document.getElementById("t-rest-life");life.value="94";life.dispatchEvent(new Event("input"))')
  await run('document.getElementById("t-list").querySelectorAll("button")[1].click()')
  assert.equal(await run('document.getElementById("t-rest-life").value'),"94")
  await run('document.getElementById("t-list").querySelector("button").click();document.getElementById("t-rest-default").click()')
  assert.equal(await run('document.getElementById("t-rest-life").value'),"")
  await capture('editor')
  const initial=await run('document.getElementById("t-json").value')
  await run('document.getElementById("t-down").click();document.getElementById("t-enable").click()')
  assert.equal(await run('JSON.parse(document.getElementById("t-json").value).disabled'),true)
  await run('document.getElementById("t-enable").click();document.getElementById("t-up").click()')
  assert.equal(await run('JSON.parse(document.getElementById("t-json").value).label'),JSON.parse(initial).label)
  await run('document.getElementById("t-combo").click()')
  await wait(600)
  assert.equal(await run('JSON.parse(document.getElementById("t-json").value).combo.length'),2)
 }
 }
 assert.deepEqual(errors,[])
}finally{
 if(process.argv.includes('--close'))await send('Browser.close')
 ws.close()
}
