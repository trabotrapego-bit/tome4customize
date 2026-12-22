"use strict";
const $ = id => document.getElementById(id);
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const num = x => x == null ? "—" : x.toLocaleString("en-US");
const wait = ms => new Promise(resolve => setTimeout(resolve,ms));
const paths = {
  pause:"M8 5v14M16 5v14", play:"M6 4l14 8-14 8Z",
  shield:"M12 2 3 6v6q0 6 9 10 9-4 9-10V6ZM8 12l3 3 5-6",
  flag:"M5 22V4q3-3 7 0t8 0v10q-3 3-8 0t-7 0",
  place:"M20 10q0 5-8 12-8-7-8-12a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  image:"M3 4h18v16H3ZM3 17l5-5 4 4 3-3 6 6M17 9a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  expand:"M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6",
  chart:"M3 3v18h18M6 15l5-6 4 3 6-8m-5 0h5v5",
  info:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v1",
  scroll:"M8 3h12q2 0 2 5h-5m1-3v12q0 4-4 4H5q-3 0-3-5h12q0 4 2 4M5 16V7q0-4 4-4m0 5h5m-5 4h4",
  target:"M21 12a9 9 0 1 1-9-9m4 9a4 4 0 1 1-4-4m0 4 9-9m-1 1h-4V1m0 7h5V4",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  download:"M12 2v14m-5-5 5 5 5-5M3 16v5h18v-5",left:"M15 5l-7 7 7 7",right:"M9 5l7 7-7 7",
  close:"M5 5l14 14M19 5 5 19",
  life:"M12 21C9 17 1 13 2 7 3 2 9 2 12 7c3-5 9-5 10 0 1 6-7 10-10 14Z",
  stamina:"M14 1 4 14h7l-1 9 10-14h-7Z",
  ammo:"M3 21 20 4M20 4l-1 7m1-7-7 1M4 15l1 5 5 1m-3-9 1 5 5 1",
  xp:"m12 2 3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1Z",
};
function icon(k){return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[k]}"/></svg>`}
document.querySelectorAll("[data-i]").forEach(e=>e.innerHTML=icon(e.dataset.i));
let trees="",stars="";
for(let i=0;i<67;i++){
  const x=123+(i*57%326),y=3+(i*31%71);
  if((x-333)**2+(y-70)**2>1700)stars+=`<circle cx="${x}" cy="${y}" r="${i%8?.48:1}" fill="#fbd595" opacity=".68"/>`;
  const scale=.22+(i*13%47)/100;
  trees+=`<use href="#fir" transform="translate(${x} ${105+Math.sin(x/41)*8+Math.sin(i*7)*10}) scale(${scale})" fill="#24423f"/>`;
}
$("stars").innerHTML=stars;
$("forest").innerHTML=trees+'<path fill="#24423f" d="m103 111 94 9 64-16 84 15 95-25v68H103Z"/>';
let data, run, selected=0, frozen=false, connected=false, unit="dps", logMode="all";
let page=1, sort=5, order=-1, filtered=[], hover=null, camera=0, shotURL=null;
const size=7;
const ranks={normal:"普通",critter:"小型",rare:"稀有",elite:"精英",boss:"首领",elite_boss:"精英首领",unique:"独特"};
const statusText={ok:"界面只读采样",offline:"等待游戏启动",waiting:"等待角色界面",disabled:"已关闭内存读取",unsupported:"版本不符，已拒绝读取",unavailable:"界面不可读，仅采集公开日志"};
const isCurrent=()=>run && run.number===data.runs.length;
const isAlder=()=>run?.number===4 && run.name==="Alder";
const baseline=()=>data.runs[isAlder()?2:0];
const isLive=()=>connected && isCurrent() && data.connected && !frozen;
function state(){
  const msg=frozen?"刷新已暂停":!connected?"观察器断开":!data?"连接中":!isCurrent()?"历史记录":data.connected?(data.status==="ok"?"实时观察":"游戏已连接"):"游戏离线";
  $("linkState").className=isLive()?"online":frozen||!connected?"warning":"";
  $("linkState").lastElementChild.textContent=msg;
  $("freeze").firstElementChild.innerHTML=icon(frozen?"play":"pause");
  $("freeze").title=frozen?"恢复面板刷新":"暂停面板刷新";
  $("freeze").setAttribute("aria-label",$("freeze").title);
  const warning=(!connected?"本地观察器未连接，画面已停留在上次读取的记录。":frozen?"已暂停面板刷新。采集仍在继续。":data?.issue||"");
  $("warning").hidden=!warning;
  $("warning").textContent=warning;
}
function options(target, values, labels, empty){
  const el=$(target), old=el.value;
  el.replaceChildren(...(empty?[new Option(empty,"")]:[]),...values.map(v=>new Option(labels(v),v)));
  if(values.some(v=>String(v)===old))el.value=old;
}
function render(){
  const prev=run?.number;
  run=data.runs.find(a=>a.number===selected)||data.runs.at(-1);
  state();
  options("run",data.runs.slice().reverse().map(a=>a.number),n=>"第 "+n+" 局  ·  "+(data.runs[n-1].dead?"已阵亡":n===data.runs.length?(data.connected?"当前战局":"最近进度"):"历史记录"));
  $("run").value=run.number;
  $("stamp").textContent=isCurrent()? (data.connected?"最近变化  ":"最后记录  ")+data.changed+"  北京时间":"历史记录  ·  "+run.zone;
  $("adapter").textContent="仅本机可见    /    "+(statusText[data.status]||"等待连接");
  $("name").textContent=run.name;
  $("mode").textContent=run.mode==="Exploration"?"探索模式 · 无限复活  /  阵亡 "+run.deaths+" 次":"永久死亡";
  $("className").textContent=isAlder()?"噩梦 · 科纳克人 · 弓箭手":run.number<=2||run.name==="Linden"?"普通 · 科纳克人 · 弓箭手":"原版冒险者";
  $("level").textContent="Lv. "+run.level;
  $("place").lastElementChild.textContent=(run.zone||"等待区域消息").replace(/^Trollmire \((\d+)\)$/,"巨魔沼泽 · 第 $1 层").replace(/^Dreadfell \((\d+)\)$/,"恐惧王座 · 第 $1 层")+(run.dead?" · 阵亡":"");
  const h=run.hud;
  const vals=[["life","生命","#e77d72"],["stamina","体力","#e3b568"],["ammo","箭矢","#68c4b1"],["xp","经验","#84abda"]];
  if(h?.shield)vals.splice(1,0,["shield","护盾","#93beed"]);
  $("resources").innerHTML=vals.map(([k,label,color])=>{
    let v=h?.[k],pct=k==="xp"?v:v?.[1]?v[0]/v[1]*100:0;
    let text=v==null?"—":k==="xp"?v+"%":v[0]+(v[1]?"<span> / "+v[1]+"</span>":"");
    return `<div class="stat" style="--color:${color}"><b data-i="${k}">${icon(k)}</b><label>${label}</label><div class="track"><div style="width:${Math.max(0,Math.min(100,pct||0))}%"></div></div><output>${text}</output></div>`;
  }).join("");
  const won=run.number===3&&run.name==="Linden";
  $("proof").disabled=!isLive()&&!won&&(run.number>2||(run.number===2&&data.changed!=="2026-12-18 00:07:02"));
  $("proof").querySelector("span").textContent=isLive()?"查看实时画面":$("proof").disabled?"暂无记录画面":won?"查看胜利画面":run.dead?"查看阵亡画面":"查看暂停时的画面";
  if(prev!==run.number){
    page=1;$("query").value="";$("rank").value="";$("enemyLv").value="";
    $("feed").scrollTop=0;
  }
  const unique=i=>[...new Set(run.enemies.map(r=>r[i]))];
  options("enemyLv",unique(0).sort((a,b)=>a-b),n=>"Lv. "+n,"全部等级");
  options("rank",unique(1),k=>ranks[k]||k,"全部位阶");
  $("compareLabel").hidden=run.number===1;
  $("compareLabel").lastChild.textContent="对照第 "+baseline().number+" 局";
  $("legend").textContent="第 "+run.number+" 局";
  draw();messages();enemies();
}
function draw(){
  if(!run)return;
  const v=run.levels.find(r=>r.level===run.level),digits=unit==="dps"?4:2;
  $("metricName").textContent="Lv. "+run.level+" "+(unit==="dps"?"秒均输出":"回合均输出");
  $("rate").textContent=v?.[unit]?.toFixed(digits)??"—";
  $("damage").textContent=num(v?.seconds?v.total:null);
  $("seconds").textContent=num(v?.seconds||null);
  $("kills").textContent=num(run.kills);
  const compare=run.number!==1&&$("compare").checked;
  const series=compare?[baseline(),run]:[run];
  const maxLevel=Math.max(...series.map(r=>r.level));
  const W=$("plot").clientWidth,H=$("plot").clientHeight;
  const margin=unit==="dps"?35:39,w=W-margin-18,h=H-36,b=h+9;
  const max=Math.max(0,...series.flatMap(r=>r.levels.map(l=>l[unit]||0)));
  const p=10**Math.floor(Math.log10((max||1)/4));
  const step=[1,1.5,2,2.5,3,4,5,6,8,10].find(x=>x*p*4>=max)*p;
  const x=lv=>margin+(maxLevel<=1?w/2:w*(lv-1)/(maxLevel-1)),y=val=>b-h*val/(4*step);
  const skip=Math.max(1,Math.ceil((maxLevel-1)*32/w));
  let svg="";
  for(let i=0;i<=4;i++){
    svg+=`<path d="M${margin} ${y(i*step)}h${w}" stroke="#2c3b40" stroke-dasharray="${i?'3 4':'0'}"/>
      <text x="${margin-9}" y="${y(i*step)+4}" text-anchor="end">${+(i*step).toFixed(4)}</text>`;
  }
  svg+=`<text x="1" y="${H-4}">Lv.</text>`;
  for(let i=1;i<=maxLevel;i++){
    if(i!==maxLevel&&((i-1)%skip!==0||maxLevel-i<skip*.7))continue;
    svg+=`<text x="${x(i)}" y="${H-4}" text-anchor="middle">${i}</text>`;
  }
  let has=false;
  for (const r of series){
    const current=r.number===run.number,color=current?"#efc37a":"#5bc4b2";
    const points=r.levels.filter(l=>l[unit]!=null);
    let sections=[];
    for (const l of points){
      if(sections.at(-1)?.at(-1).level!==l.level-1)sections.push([]);
      sections.at(-1).push(l);
    }
    if(points.length)has=true;
    svg+=`<defs><linearGradient id="area${r.number}" x2="0" y2="1"><stop stop-color="${color}" stop-opacity=".23"/><stop offset="1" stop-color="${color}" stop-opacity=".008"/></linearGradient></defs>`;
    for(const section of sections){
      const line="M"+section.map(l=>x(l.level)+","+y(l[unit])).join(" L");
      const last=x(section.at(-1).level),first=x(section[0].level);
      svg+=`<path d="${line} L${last} ${b} L${first} ${b} Z" fill="url(#area${r.number})"/><path d="${line}" fill="none" stroke="${color}" stroke-width="2.2" stroke-linejoin="round"/>`;
      for(const l of section){
        const hot=l.level===run.level&&current;
        if(hot)svg+=`<circle cx="${x(l.level)}" cy="${y(l[unit])}" r="10" fill="${color}" opacity=".15"/>`;
        svg+=`<circle cx="${x(l.level)}" cy="${y(l[unit])}" fill="${hot?color:'#142125'}" stroke="${color}" stroke-width="2" r="${hot?4.6:3.1}"/>`;
      }
    }
    if(current&&points.length===1&&hover===null){
      const l=points[0],left=x(l.level)>W-94;
      svg+=`<text style="fill:${color};font-weight:600" x="${x(l.level)+(left?-10:10)}" text-anchor="${left?'end':'start'}" y="${Math.max(14,y(l[unit])-9)}">${l[unit].toFixed(digits)}</text>`;
    }
  }
  if(!has)svg+=`<text x="${W/2}" y="${H/2}" text-anchor="middle">等待成对的游戏日历读数</text>`;
  if(hover!==null){
    const lv=Math.min(maxLevel,Math.max(1,hover));
    const html=[...series].reverse().map(r=>{
      const l=r.levels.find(i=>i.level===lv);
      return "第 "+r.number+" 局　"+(l?.[unit]!=null?`${l[unit].toFixed(digits)}<br>${num(l.total)} 伤害 / ${num(l.seconds)} 秒`:"无计时样本");
    });
    svg+=`<path d="M${x(lv)} 4V${b}" stroke="#e2d096" stroke-dasharray="3 3" opacity=".65"/>`;
    $("tip").innerHTML="<strong>玩家 Lv. "+lv+"</strong><br>"+html.join("<br>");
    $("tip").hidden=false;
    $("tip").style.left=Math.max(0,Math.min(W-$("tip").offsetWidth,x(lv)+(x(lv)>W*.55?-$("tip").offsetWidth-10:12)))+"px";
  }else $("tip").hidden=true;
  $("chart").innerHTML=svg;
  $("plot").onpointermove=e=>{
    const px=e.clientX-$("plot").getBoundingClientRect().x-margin;
    const level=Math.min(maxLevel,Math.max(1,Math.round(px/w*(maxLevel-1))+1));
    if(hover!==level){hover=level;draw()}
  };
  $("plot").onkeydown=e=>{
    if(["ArrowLeft","ArrowRight"].includes(e.key)){
      e.preventDefault();
      hover=Math.min(maxLevel,Math.max(1,(hover??run.level)+(e.key==="ArrowLeft"?-1:1)));draw();
    }
  };
}
function messages(){
  let lines=run.feed.slice().reverse();
  const tags={log:"消息",kill:"击杀",hurt:"受击",attack:"攻击",level:"升级",note:"记录",zone:"区域"};
  if(logMode==="combat")lines=lines.filter(([k])=>["kill","hurt","attack","level"].includes(k));
  else lines=lines.filter(([,s])=>!s.startsWith("Ran for ")&&!s.startsWith("Rested for ")&&s!=="Saving game...");
  const old=$("feed").scrollTop;
  $("feed").innerHTML=lines.map(([k,s])=>{
    const msg=esc(s).replace(/(\d+)(?= [\w-]+ damage)/g,"<strong>$1</strong>");
    return `<div class="line ${k}"><span class="tag">${tags[k]||'消息'}</span><p>${msg}</p></div>`;
  }).join("")||'<div class="muted">暂无相关消息</div>';
  $("feed").scrollTop=old;
}
function enemies(){
  const q=$("query").value.trim().toLowerCase(),lv=$("enemyLv").value,rank=$("rank").value;
  filtered=run.enemies.filter(r=>(!lv||r[0]===+lv)&&(!rank||r[1]===rank)&&r[2].toLowerCase().includes(q));
  filtered.sort((a,b)=>order*(sort===2?a[sort].localeCompare(b[sort]):a[sort]-b[sort])||a[0]-b[0]||a[2].localeCompare(b[2]));
  const n=filtered.reduce((sum,r)=>sum+r[3],0), max=Math.max(1,...filtered.map(r=>r[6]));
  $("samples").textContent=num(n)+" 满血样本";
  $("totals").textContent=filtered.length+" 组  ·  本局 "+run.cards+" 次观测"+(run.review?"  ·  "+run.review+" 待复核":"");
  const pages=Math.max(1,Math.ceil(filtered.length/size));
  page=Math.min(pages,Math.max(page,1));
  $("page").textContent=page+" / "+pages;
  $("prev").disabled=page===1;$("next").disabled=page===pages;$("export").disabled=!n;
  document.querySelectorAll("[data-sort]").forEach(b=>b.className=+b.dataset.sort===sort?"sorted "+(order===1?"asc":"desc"):"");
  const rows=filtered.slice((page-1)*size,page*size);
  $("body").innerHTML=rows.map(([lv,r,name,count,min,med,high,vals])=>`<tr title="满血观测值　${vals.join(' / ')}">
    <td>${lv}</td><td>${esc(name)}</td><td>${esc(ranks[r]||r)}</td><td class="num">${count}</td>
    <td class="num">${num(med)}</td><td class="range"><div class="interval"><span>${num(min)}</span><div class="bar">
    <i style="left:${min/max*100}%;width:${(high-min)/max*100}%"></i><i style="left:${med/max*100}%"></i></div><span>${num(high)}</span></div></td></tr>`).join("")||
    '<tr><td colspan="6" class="noresult">没有符合条件的满血样本</td></tr>';
}

function modal(title,html,shot=false){
  $("title").textContent=title;
  $("modal").className=shot?"shot":"";
  $("content").innerHTML=html;
  $("modal").showModal();
}
$("close").onclick=()=>$("modal").close();
$("modal").addEventListener("close",()=>{
  ++camera;
  if(shotURL)URL.revokeObjectURL(shotURL);
  $("content").replaceChildren();
});
$("ruleBtn").onclick=()=>{
  if(!data)return;
  const cat={public:"可见",analysis:"仅统计",blocked:"已排除"};
  modal("只读规则",data.policy.map(([k,s,n])=>
    `<div class="rule"><span class="badge ${k}">${cat[k]}</span><div>${esc(s)}<br><small>${esc(n)}</small></div></div>`).join("")+
    "<p>这台电脑上的观察器只能读取指定的原版游戏。界面字段未通过校验时，实时判断会暂停。战局动态从新到旧排列，仅节选公开消息。</p><p>输出按计时片段起始等级归组。敌人血量只统计界面显示为 100% 的去重观测，单样本无法说明总体分布。</p>");
};
$("proof").onclick=async()=>{
  if(!isLive()){
    modal("第 "+run.number+" 局 · 记录画面",`<img src="/proof/${run.number}" alt="历史记录截图"><p>这是保存的游戏截图，当前没有读取其他窗口。</p>`,true);
    return;
  }
  const token=++camera;
  modal("原版窗口 · 实时画面",'<img id="frame" alt="游戏窗口" hidden><p id="frameText">获取窗口画面中…</p>',true);
  while(token===camera&&isLive()){
    try{
      const r=await fetch("/frame",{signal:AbortSignal.timeout(3500)});
      if(r.status!==200)throw Error();
      const b=await r.blob();
      if(camera!==token)return;
      if(shotURL)URL.revokeObjectURL(shotURL);
      shotURL=URL.createObjectURL(b);
      $("frame").src=shotURL;$("frame").hidden=false;
      $("frameText").textContent="仅显示指定游戏窗口，每秒更新一次。";
    }catch{
      if(camera!==token)return;
      $("frame").hidden=true;
      $("frameText").textContent="当前窗口画面不可用，请检查游戏是否最小化。";
    }
    await wait(1100);
  }
  if(token===camera){$("frame").hidden=true;$("frameText").textContent="实时画面已停止。"}
};
$("export").onclick=()=>{
  const cell=v=>'"'+String(v).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
  const csv=[["敌人等级","位阶","单位","满血观测数","最小","中位数","最大","所有观测值"],...filtered.map(r=>[...r.slice(0,7),r[7].join(" ")])].map(row=>row.map(cell).join(",")).join("\r\n");
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8"}));
  a.download="tome-run-"+run.number+"-hp.csv";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
};
$("compare").onchange=draw;
$("run").onchange=()=>{selected=+$("run").value===data.runs.length?0:+$("run").value;hover=null;render()};
$("plot").onpointerleave=$("plot").onblur=()=>{hover=null;draw()};
for(const id of ["units","logMode"]){
  const btns=[...$(id).querySelectorAll("button")];
  for(const b of btns)b.onclick=()=>{
    if(!run)return;
    btns.forEach(el=>el.setAttribute("aria-pressed",el===b));
    if(id==="units"){unit=b.dataset.value;draw()}else{logMode=b.dataset.value;$("feed").scrollTop=0;messages()}
  };
}
document.querySelectorAll("[data-sort]").forEach(b=>b.onclick=()=>{
  if(!run)return;
  const s=+b.dataset.sort;order=s===sort?-order:(s===2||s===0?1:-1);sort=s;page=1;enemies();
});
for(const k of ["query","rank","enemyLv"])$(k).oninput=()=>{if(run){page=1;enemies()}};
$("reset").onclick=()=>{if(run){page=1;$("rank").value=$("enemyLv").value=$("query").value="";enemies()}};
$("prev").onclick=()=>{page--;if(run)enemies()};$("next").onclick=()=>{page++;if(run)enemies()};
$("freeze").onclick=()=>{frozen=!frozen;state();if(run)render()};
new ResizeObserver(draw).observe($("plot"));
async function sync(){
  let cursor="";
  for(;;){
    if(frozen){await wait(230);cursor="";continue}
    try{
      const r=await fetch("/api/panel?after="+encodeURIComponent(cursor),{signal:AbortSignal.timeout(4800)});
      if(frozen)continue;
      if(r.status===204){connected=true;state();continue}
      if(!r.ok)throw Error("local service");
      const next=await r.json();
      if(frozen)continue;
      connected=true;data=next;cursor=next.cursor;render();
      await wait(260);
    }catch(err){
      if(!frozen){connected=false;cursor="";state()}
      console.warn(err);
      await wait(1600);
    }
  }
}
sync();
