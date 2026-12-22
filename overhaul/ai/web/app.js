"use strict";
const $=id=>document.getElementById(id);
const h=x=>String(x??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num=(x,n=0)=>x==null?"—":Number(x).toLocaleString("zh-CN",{maximumFractionDigits:n});
const secs=ms=>num(ms/1000,2)+" s";
const list=x=>Array.isArray(x)?x:[];
const tabs=["战局总览","实时地图","玩家分析","敌人档案","战斗分析","装备记录","死亡回顾","事件时间线","AI 与性能","战术编排"];
const colors={hp:"#77d5b4",stamina:"#e5bd7a",ammo:"#7ebcde",mana:"#8f9ff2",air:"#9ad3cf"};
const labels={hp:"生命",ammo:"弹药",mana:"法力",air:"空气",stamina:"耐力",psi:"灵能",vim:"活力",hate:"仇恨",positive:"正能量",negative:"负能量",equilibrium:"失衡",feedback:"反馈"};
const stage={archive:"只读回顾",birth:"创建角色",ready:"等待指令",dialog:"等待选择",running:"高速运行",saving:"存档中",settling:"结算中",loading:"正在载入",starting:"启动中",offline:"历史记录"};
const reasons={frozen:"陷入冰封","unseen-hit":"视野外受击",archive:"战局回顾",projectile:"来袭投射物",impaired:"感知受阻",visited:"已到访",revisit:"待回访",boss:"发现首领",review:"战术复核",paused:"已暂停",manual:"手动接管",saved:"已存档","combat-loop":"战况停滞","path-obstructed":"路径受阻",dialog:"出现对话",budget:"本批完成",exit:"到达出口",explored:"探索结束",action:"单次行动",clear:"交战结束",executing:"执行策略","low-life":"生命危险",death:"阵亡",ready:"已就绪",overworld:"到达世界地图","zone-changed":"区域变更","route-loop":"路线重复",winner:"主线胜利"};
const kinds={inscribe:"铭刻",keep:"保留物品",death_duplicate:"重复记录",projectile:"投射物",action:"行动",death:"死亡",damage:"伤害",state:"状态",skill:"技能",heal:"治疗",drop:"落地",pickup:"拾取",wear:"穿戴",takeoff:"卸下",shot:"射击",melee:"近战",level:"升级",zone:"进入区域",profile:"档案",spawn:"生成",start:"指令",stop:"中止",winner:"胜利","effect+":"获得效果","effect-":"移除效果"};
Object.assign(reasons,{"floor-clear":"可达区域探索完成","weapon-unavailable":"远程武器不可用",tactics:"没有可用战术",air:"空气不足",encumbered:"超出负重","no-progress":"行动未推进","no-autoexplore":"此地禁用自动探索"});
Object.assign(reasons,{"policy-stop":"战术要求暂停","time-limit":"达到本层时间上限"});
kinds.tactic="战术选择";
reasons["predicted-overload"]="预计换装后超重，等待决策";
Object.assign(kinds,{extract:"提取宝石",recycle:"装备转化",store:"暂存装备",transfer:"转交队友",carve:"制作炼金宝石","danger-settled":"低生命结算",passage:"动态通道"});
Object.assign(reasons,{"passage-risk":"临时通道遇险","passage-choice":"通道内待选择","passage-exit":"已到出口，清层未确认","passage-review":"已停在稳固地面","passage-blocked":"通道阻塞"});
Object.assign(reasons,{withdraw:"请求撤回上一层",withdrawn:"撤回并存档","withdraw-interrupted":"撤退中断"});
const tasks={floor:"清理当前楼层",explore:"探索",walk:"移动",rest:"休息",fight:"战斗",wait:"等待",sequence:"连续行动"};
let live={},totals={},view=0,offset=0,filters={},records=[],archive="",selected=0,generation=0;
let lastRefresh=0,lastRun="",lastEvents=-1,dirty=true,notice=0,loading=false;
const run=()=>archive||live.run||"";
const hist=()=>archive&&archive!==live.run;
const badge=(text,style="")=>`<span class="${style}">${h(text)}</span>`;
const stat=(label,value,hint="",tone="")=>`<div class="stat"><small>${h(label)}</small><b class="${tone}">${h(value)}</b><small>${h(hint)}</small></div>`;
const row=(a,b)=>`<div class="row"><span class="muted">${h(a)}</span><span>${h(b)}</span></div>`;
const box=(title,content,tag="")=>`<article><div class="head"><h2>${h(title)}</h2><span>${h(tag)}</span></div>${content}</article>`;
const empty=(s="暂无记录")=>`<div class="empty">${h(s)}</div>`;
const bar=(a,b,c)=>`<div class="bar"><i style="width:${Math.max(0,Math.min(100,100*a/(b||1)))}%;background:${c}"></i></div>`;
const tint=(value)=>({unique:"gold",rare:"red",ego:"green",randart:"blue"})[value]||"";
function table(cols,rows,more=false){
 if(!rows.length)return empty();
 return `<div class="scroller"><table><thead><tr>${cols.map(t=>"<th>"+h(t)+"</th>").join("")}</tr></thead><tbody>${rows.map((r,i)=>`<tr ${more?'data-i="'+i+'" tabindex="0"':""}>${r.map(c=>"<td>"+h(c)+"</td>").join("")}</tr>`).join("")}</tbody></table></div>`;
}
function pager(){
 return `<div class="row hint"><button data-page="-1" ${offset?"":"disabled"}>上页</button>第 ${offset/60+1} 页 · 选择一行查看详情<button data-page="1" ${records.length===60?"":"disabled"}>下页</button></div>`;
}
async function api(route,params={}){
 const res=await fetch("/api/"+route+"?"+new URLSearchParams(params));
 const data=await res.json();
 if(!res.ok)throw Error(data.error||res.statusText);
 return data;
}
function warn(text){
 $("alert").textContent=text; $("alert").hidden=!text; notice=Date.now()+4000;
}
async function control(cmd){
 try{
  const res=await fetch("/api/panel",{method:"POST",headers:{"Content-Type":"application/json","X-AI-Panel":"1"},
   body:JSON.stringify({cmd,session:live.session,rev:live.rev,value:!live.show})});
  const reply=await res.json();
  if(!res.ok)throw Error(reply.error);
  dirty=true; warn("");
 }catch(e){warn(e.message)}
}
let patrolBusy=false
async function decidePatrol(choice){
 if(patrolBusy||hist()||live.offline||!live.dialog?.patrol||live.campaign?.running)return
 patrolBusy=true
 showPatrol()
 try{
  const res=await fetch("/api/panel",{method:"POST",headers:{"Content-Type":"application/json","X-AI-Panel":"1"},
   body:JSON.stringify({cmd:"patrol",choice,session:live.session,rev:live.rev})})
  const result=await res.json()
  if(!res.ok)throw Error(result.error)
  dirty=true
  $("patrol-question").hidden=true
 }catch(e){warn(e.message)}
 finally{patrolBusy=false}
}
function showPatrol(){
 const ask=live.dialog?.patrol
 const show=ask&&live.phase==="dialog"&&!live.offline&&!hist()
 $("patrol-question").hidden=!show
 if(show){
  $("patrol-name").textContent="遭遇巡逻队　"+ask.name
  $("patrol-fight").disabled=$("patrol-skip").disabled=patrolBusy||!!live.campaign?.running
 }
}
$("patrol-skip").onclick=()=>decidePatrol("skip")
$("patrol-fight").onclick=()=>decidePatrol("fight")
function resources(p){
 const floor=p.dieAt||0,items={hp:{current:p.hp,max:p.maxhp},...p.resources};
 const air=items.air,showAir=air&&(air.current<air.max||air.water||air.terrain||air.suffocating);
 const status=showAir?(air.noBreath?"无需呼吸":air.water?"水下呼吸生效":air.terrain<0?
   (air.suffocating?"正在缺氧 · ":"")+"地形 "+num(air.terrain,1)+" · 自然恢复 "+num(air.regen,1):air.suffocating?"正在缺氧":"恢复中"):"";
 return Object.entries(items).filter(([k,v])=>k!=="air"||showAir).map(([k,v])=>
 (k==="gems"?row("炼金宝石",num(v.current)+" 枚"):row(k==="soul"?"灵魂":labels[k]||k,num(v.current,1)+" / "+num(v.max,1))+
 (k==="hp"&&floor?bar(v.current-floor,v.max-floor,colors.hp)+row("死亡阈值",num(floor,1)):bar(v.current,v.max,colors[k]||colors.mana)))).join("")+
 (showAir?row("呼吸",status):"")+
 row("负重",num(p.load)+" / "+num(p.maxLoad))+row("经验",num(p.xp,1)+" / "+num(p.nextXP,1))+bar(p.xp,p.nextXP,"#a49de0")+
 `<div class="row hint"><span>护盾　${num(p.shield)}</span><span>金币　${num(p.gold,1)}</span><span>速度　${num(p.speed*100)}%</span></div>`;
}
function mapBlock(big=false){
 return box("探索地图",`<canvas id="map" class="${big?"large":""}" aria-label="当前角色已探索的区域"></canvas><div class="legend">${[["玩家","#75d6b6"],["敌人","#f3917d"],["友方","#7fb9df"],["耗气地形","#337c9b"],["出口","#e5bd7a"],["物品","#be99d9"],["陷阱","#ed737c"]].map(([n,c])=>`<span><i style="background:${c}"></i>${n}</span>`).join("")}</div>`,
        live.player?`${live.zone}　·　${live.depth} 层　 (${live.player.x}, ${live.player.y})`:"等待地图");
}
function draw(){
 const canvas=$("map");if(!canvas)return;
 const ctx=canvas.getContext("2d"),p=live.player,rows=list(live.map?.rows);
 const w=canvas.width=Math.round(canvas.clientWidth*devicePixelRatio),hh=canvas.height=Math.round(canvas.clientHeight*devicePixelRatio);
 if(!rows.length||!p){ctx.fillStyle="#91aaa8";ctx.font="15px sans-serif";ctx.textAlign="center";ctx.fillText("进入地图后显示探索进度",w/2,hh/2);return}
 const size=Math.min((w-20)/rows[0].length,(hh-20)/rows.length),ox=(w-size*rows[0].length)/2,oy=(hh-size*rows.length)/2;
 const tile=(x,y,c,g=0)=>{ctx.fillStyle=c;ctx.fillRect(ox+x*size+g,oy+y*size+g,size-g*2+.1,size-g*2+.1)};
 const palette={"#":"#263739",".":"#526b67","~":"#337c9b","+":"#a98966",">":"#e5bd7a","<":"#e5bd7a","*":"#ab945d"};
 rows.forEach((r,y)=>[...r].forEach((t,x)=>{if(palette[t])tile(x,y,palette[t],t==="#"?.45:.18)}));
 for(const a of list(live.map.points))if(a.symbol==="!")tile(a.x,a.y,"#ed737c",size*.12);else if(a.symbol==="$")tile(a.x,a.y,"#be99d9",size*.22);
 for(const a of list(live.visible))tile(a.x,a.y,a.hostile?"#f3917d":"#7fb9df");
 const x=ox+(p.x+.5)*size,y=oy+(p.y+.5)*size;
 ctx.beginPath();ctx.arc(x,y,Math.max(size,6),0,Math.PI*2);
 ctx.strokeStyle="#75d6b6";ctx.lineWidth=2;ctx.stroke();tile(p.x,p.y,"#75d6b6");
 canvas.onmousemove=e=>{
  const a=Math.floor((e.offsetX*devicePixelRatio-ox)/size),b=Math.floor((e.offsetY*devicePixelRatio-oy)/size);
  const here=[...list(live.visible),...list(live.map.points)].filter(z=>z.x===a&&z.y===b);
  canvas.title=here.map(z=>z.name).join(" · ")+(rows[b]?.[a]?.trim()?` (${a}, ${b})`:"");
 };
}
function trend(values){
 if(!values.length)return empty();
 const max=Math.max(...values.map(v=>v.hp),1);
 const points=values.map((v,i)=>`${20+530*i/Math.max(values.length-1,1)},${137-120*v.hp/max}`);
 return `<svg class="chart" viewBox="0 0 570 166"><path d="M20 17H550 M20 77H550 M20 137H550" stroke="#304149" fill="none"/><polyline points="${points.join(" ")}" stroke="#75d6b6" fill="none" stroke-width="2.5"/>${points.map((pt,i)=>`<circle cx="${pt.split(",")[0]}" cy="${pt.split(",")[1]}" r="3" fill="#75d6b6"><title>Lv. ${values[i].level} · ${num(values[i].hp)}</title></circle>`).join("")}<text x="20" y="160" fill="#94a8af" font-size="12">LV. ${values[0].level}</text><text x="550" y="160" fill="#94a8af" text-anchor="end" font-size="12">${num(max)} HP</text></svg>`;
}
function summary(){
 const p=live.player||{},m=live.metrics||{},k=totals;
 $("stats").innerHTML=(hist()?stat("累计行动",num(k.actions)):stat("当前等级",p.level?"Lv. "+p.level:"—",p.descriptor?.subclass||"创建角色","gold"))+
 stat("击杀",num(k.kills),"含召唤物归属")+stat("死亡",num(k.deaths),"玩家阵亡","red")+
 stat("有效伤害",num(k.dealt||0),"不计过量伤害","green")+stat("实际承伤",num(k.taken||0),"扣除吸收后")+
 (hist()?stat("命中次数",num(k.hits)):stat("批量行动 / 秒",num(live.activeMs?(live.batchActions??live.actions)*1000/live.activeMs:0,1),`实时 ${num(m.aps,1)} 次/秒`,"blue"));
}
function render(){
 const p=live.player||{},k=totals,m=live.metrics||{},phase=stage[live.phase]||live.phase;
 const why=reasons[live.reason]||live.reason||"—";
 const skillRows=list(k.skills).map(s=>[s.skill,s.hits,num(s.total),num(s.overkill)]);
 const growth=box("生命成长",trend(list(k.growth)),"各等级最高生命");
 const fight=live.cost?.[live.cost?.latest||"boss"];
 const alert=live.lastDanger;
 const alarm=alert?row("最近低生命警报",`第 ${alert.at} 动 · 阈值 ${num(alert.threshold,1)}`)+row("触发时 → 恢复控制时",`${num(alert.hp,1)} → ${alert.readyHp==null?"结算中":num(alert.readyHp,1)}`):"";
 const info=row("当前策略",tasks[live.task]||live.task||"待命")+row("执行状态",phase)+row("最新结果",why)+alarm+row("弹窗",live.dialog?.title||live.dialog?.kind||"无")+
  (fight?row(live.cost?.latest==="combat"?"遭遇方案":"首领方案",fight.plan)+row("最近目标",fight.target)+row("最近规则",fight.label)+
    (fight.aim?row("锥形瞄准",fight.aim.x+"，"+fight.aim.y):"")+
    (fight.landing?row(fight.landing.requestedX!=null?"实际落点":"计划落点",fight.landing.x+"，"+fight.landing.y):"")+
    (fight.step?row("连招进度",fight.step+" / "+fight.total):"")+row("本场决策",fight.decisions):"");
 const hero=box(p.name||"等待角色",p.name?resources(p):empty("可在游戏中建角，或使用 create 命令"),p.descriptor?.subrace||"");
 const messages=box("战局动态",`<div id="activity">${list(live.lines).slice().reverse().map(t=>`<div class="message">${h(t)}</div>`).join("")||empty()}</div>`,"公开消息");
 let html="";
 if(hist()&&[0,1,2,8].includes(view))html=box("战局历史",growth+table(["等级","最大生命","行动"],list(k.growth).map(g=>[g.level,g.hp,g.actions])),"当前筛选")+box("伤害贡献",table(["技能 / 类型","段数","有效伤害","过量"],skillRows));
 else if(view===0)html=`<div class="grid"><div>${mapBlock()}${box("指挥状态",info,why)}</div><div>${hero}${messages}</div></div>`;
 else if(view===1)html=mapBlock(true)+box("可见单位",table(["名称","等级","生命","位置","转移盾"],list(live.visible).map(e=>[e.name,e.level,num(e.hp)+"/"+num(e.maxhp),e.x+", "+e.y,e.displacement?`${e.displacement.target} · ${num(e.displacement.chance)}% · 余 ${num(e.displacement.absorbs)} · ${e.displacement.turns} 回合`:"—"])))+box("已知地点",table(["地形","位置"],list(live.map?.points).map(e=>[e.name,e.x+", "+e.y])))+box("楼层记录",table(["区域","层","状态","已知格占比","回访备注","已见地点"],records.map(e=>[e.zone,e.depth,reasons[e.status]||e.status,e.cells?num(e.known*100/e.cells,1)+"%":"—",e.note,e.places?JSON.parse(e.places).map(a=>a.name+" ("+a.x+","+a.y+")").join(" · "):"—"])));
 else if(view===2)html=`<div class="grid"><div>${box("属性与强度",Object.entries(p.stats||{}).map(([k,v])=>row(k.toUpperCase(),num(v))).join("")+row("命中",num(p.attack))+row("护甲",num(p.armor))+row("闪避",num(p.defense))+row("物理强度",num(p.physical))+row("法术强度",num(p.spell))+row("精神强度",num(p.mind))+row("未分配属性 / 职业 / 通用",`${p.statPoints} / ${p.classPoints} / ${p.genericPoints}`)+row("抗性",Object.entries(p.resists||{}).map(([k,v])=>k+" "+num(v)+"%").join(" · ")||"—"))}${growth}${box("任务",table(["名称","状态"],list(live.quests).map(q=>[q.name,({0:"进行中",100:"已完成",101:"失败",102:"已交付"})[q.status]??q.status])))}</div><div>${hero}${box("技能",table(["名称","等级","冷却","维持"],list(p.skills).map(t=>[t.inscription?t.name+" · "+t.inscription:t.name,t.rank,t.cooldown,t.active?"●":""])))}</div></div>`;
 else if(view===3)html=box("单位档案",table(["名称","等级","位阶","最大生命","护甲","防御","区域","层"],records.map(e=>[e.name,e.level,e.rank,num(e.maxhp,1),num(e.profile?.armor),num(e.profile?.defense),e.zone,e.depth]),true)+pager(),"后台全量数据 · 选择单位查看天赋和装备");
 else if(view===4)html=`<div class="grid"><div>${box("伤害贡献",table(["技能 / 类型","段数","有效伤害","过量"],skillRows),"按实际掉血汇总")}${growth}</div><div>${box("攻击表现",row("命中率",k.tries?num(k.hits*100/k.tries,1)+"%":"—")+row("命中 / 尝试",`${k.hits||0} / ${k.tries||0}`)+row("暴击次数",num(k.crits||0))+row("护盾吸收",num(k.shield||0))+row("转移盾造成的失血",k.redirected==null?"无已标记记录":num(k.redirected))+row("有效治疗",num(k.healed||0))+row("每标准回合伤害",k.rounds?num(k.dealt/k.rounds,2):"—")+row("每玩家行动伤害",k.actions?num(k.dealt/k.actions,2):"—"),"命中与暴击仅统计近战和射击")}</div></div>`;
 else if(view===8)html=box("运行负载",`<div class="metrics">${stat("游戏进程 CPU",num(m.cpu,1)+"%","每核按 100% 计")}${stat("常驻内存",num(m.ram)+" MB")}${stat("逻辑步 / 秒",num(m.tps))}${stat("已写入事件",num(m.events))}${stat("等待入库",num(m.backlog))}${stat("本次行动",num(live.actions))}</div>`)+`<div class="grid"><div>${box("指挥状态",info+row("控制版本",live.rev)+row("本批逻辑",secs(live.cost?.logic||0))+row("决策前视野更新",secs(live.cost?.vision||0))+row("策略执行",secs(live.cost?.policy||0))+row("批内快照",secs(live.cost?.snapshot||0))+row("游戏计时",live.turn)+row("批量执行",secs(live.activeMs))+row("等待决策",secs(live.decisionMs))+row("指令外时间",secs(live.waitingMs))+row("精细记录",live.recording?"已开启":"已关闭"))}</div><div>${messages}</div></div>`;
 else {
  if(view===5&&!hist())html+=box("身上装备",list(p.gear).filter(o=>o.worn).map(o=>`<div class="item">${badge(o.name,tint(o.quality))}</div>`).join("")||empty());
  html+=box(tabs[view],table(["序号","计时","行动","事件","来源 / 对象","内容","位置"],records.map(e=>{
   const d=e.data;
   let note=d.item?.name||d.label||d.reason||d.skill||d.effect||d.school||d.quality||d.hp||"—";
   if(e.kind==="recycle"&&d.loadAfter!=null)note+=[d.replacedBy?" → "+d.replacedBy:"",` · 负重 ${d.loadBefore} → ${d.loadAfter} · 金币 +${num(d.gold,2)}`].join("");
   if(e.kind==="store")note+=` · 暂存于 (${d.x}, ${d.y})`;
   if(e.kind==="transfer"){
     note+=(d.loads?.receive?" ← ":" → ")+(d.slot||"队友");
     if(d.loads)note+=` · 玩家负重 ${d.loads.from} → ${d.loads.to} · 队友负重 ${d.loads.recipientFrom} → ${d.loads.recipientTo}/${d.loads.recipientMax}`;
   }
   if(e.kind==="danger-settled")note=`触发 ${num(d.hp,1)} · 阈值 ${num(d.threshold,1)} · 恢复控制 ${num(d.readyHp,1)}`;
   return [e.id,e.tick,e.action,kinds[e.kind]||e.kind,d.source||d.name||d.item?.name||d.verb||"—",note,`${e.zone} · ${e.depth}`];
  }),true)+pager(),view===6?"选择死亡查看此前行动":"按最新事件排序");
 }
 const old=$("page").querySelector(".scroller"),y=old?.scrollTop||0,x=old?.scrollLeft||0;
 $("page").innerHTML=html;
 const next=$("page").querySelector(".scroller");if(next){next.scrollTop=y;next.scrollLeft=x}
 draw();
}
async function inspect(i){
 const e=records[i]; if(!e)return;
 let data=e.profile||e,extra="";
 if(view===6){
  const prev=await api("events",{run:e.run,before:e.id,limit:75});
  extra=table(["计时","事件","来源","行动 / 掉血"],prev.filter(v=>v.data.unit==="player"||v.kind==="action").map(v=>[v.tick,kinds[v.kind],v.data.source||v.data.name,v.data.verb||num(v.data.loss,1)]));
 }
 $("inspect").innerHTML=`<h2>${h(e.name||kinds[e.kind]||e.kind)}</h2>${extra}<pre>${h(JSON.stringify(data,null,2))}</pre>`;
 $("details").showModal();
}
function navigate(i){
 view=i; offset=0; dirty=true; generation++;
 $("title").textContent=tabs[i];$("filters").hidden=i<3||i>=8;
 $("studio").hidden=i!==9;
 for(const id of ["page","stats","exports"])$(id).hidden=i===9;
 $("search").hidden=i!==3;
 $("gear-kind").hidden=i!==5;
 $("fitting").hidden=i!==5||!!hist()||!!live.offline;
 document.querySelectorAll("nav button").forEach((b,j)=>b.classList.toggle("current",i===j));
}
function downloads(){
 const table=$("table").value;
 for(const format of ["csv","jsonl"])$(format).href="/api/export?"+new URLSearchParams({run:run(),table,format});
}
async function update(){
 if(loading)return;loading=true;
 try{
  const packet=await api("state",live.snapshot?{since:live.snapshot}:{});
  live=packet.unchanged?{...live,...packet}:packet;
  const p=live.player;
  $("connection").textContent=live.offline?"只读回顾":stage[live.phase]||live.phase;
  $("connection").style.color=live.fault?"var(--red)":"var(--mint)";
  $("clock").textContent="进程 "+(live.metrics?.pid||"—")+"　·　"+new Date().toLocaleTimeString("zh-CN");
  $("strap").textContent=hist()?"历史分析":(live.zone||"MAJ'EYAL").toUpperCase()+(live.depth?"　 /　 "+live.depth+" 层":"");
  $("show").textContent=live.show?"恢复高速":"游戏画面";
  showPatrol()
  if(typeof voyagePanel!=="undefined")voyagePanel.update(live,view,!!hist());
  if(typeof fitting!=="undefined")fitting.update(live,view===5&&!hist()&&!live.offline);
  for(const b of $("controls").querySelectorAll("button")){
   const cmd=b.dataset.cmd;
   b.disabled=!!hist()||!!live.offline||(["resume","step","save"].includes(cmd)&&(live.phase!=="ready"||live.campaign?.running))||(cmd==="pause"&&live.phase!=="running"&&!live.campaign?.running);
  }
  if(live.fault)warn(live.fault);else if(Date.now()>notice)$("alert").hidden=true;
  if(lastRun!==live.run||(!$("runs").options.length)||p?.name&&$("runs").options[0]?.text==="当前 · 本局"){
   const runs=await api("runs");lastRun=live.run;
   $("runs").replaceChildren(new Option("当前 · "+(p?.name||"本局"),""),new Option("全部战局","all"),
     ...runs.filter(x=>x.run!==live.run).map(x=>new Option(x.name+" · "+x.started.slice(0,10),x.run)));
   downloads();
  }
  if(view===9){await tacticsPanel(live);return}
  const now=Date.now(),changed=live.metrics?.events!==lastEvents;
  if(dirty||changed&&now-lastRefresh>1000){
   const local=generation,params={run:run(),...($("filters").hidden?{}:filters)};
   const query={...params,limit:60,offset};if(view!==3)delete query.name;
   const which=view===3?"units":view===1?"survey":[5,6,7].includes(view)?"events":"";
   if(view===5){
    const type=$("gear-kind").value;
    query.group=type==="replaced"?"replaced":"gear";
    if(["recycle","wear","pickup","drop","transfer","store"].includes(type))query.kind=type;
   }
   if(view===6)query.group="death";
   const [t,r]=await Promise.all([api("summary",params),which?api(which,query):[]]);
   if(local!==generation)return;
   totals=t;records=r;lastRefresh=now;lastEvents=live.metrics?.events;dirty=false;
   summary();render();
  }else if(!hist()&&[0,1,2,8].includes(view)&&selected!==live.ms){
   summary();render();
  }
  selected=live.ms;
 }catch(e){$("connection").textContent="连接中断";warn(e.message)}
 finally{loading=false}
}
tabs.forEach((t,i)=>{const b=document.createElement("button");b.textContent=t;b.onclick=()=>navigate(i);$("nav").append(b)});
$("page").onclick=e=>{
 const node=e.target.closest("[data-i],[data-page]");if(!node)return;
 if(node.dataset.page){offset=Math.max(0,offset+Number(node.dataset.page)*60);dirty=true;generation++}
 else inspect(+node.dataset.i);
};
$("page").onkeydown=e=>{if(e.key==="Enter"&&e.target.matches("[data-i]"))inspect(+e.target.dataset.i)};
$("runs").onchange=e=>{archive=e.target.value;navigate(view);downloads()};
$("table").onchange=downloads;
$("controls").onclick=e=>{if(e.target.dataset.cmd)control(e.target.dataset.cmd)};
$("apply").onclick=()=>{
 filters={};for(const [id,k] of [["zone","zone"],["hero","class"],["level","level"],["search","name"]])if($(id).value)filters[k]=$(id).value.trim();
 navigate(view);
};
$("gear-kind").onchange=()=>navigate(view);
$("clear").onclick=()=>{for(const e of $("filters").querySelectorAll("input"))e.value="";$("gear-kind").value="gear";$("apply").click()};
window.onresize=draw;
navigate(0);update();setInterval(update,250);
