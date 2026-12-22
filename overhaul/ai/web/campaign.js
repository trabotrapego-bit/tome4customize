"use strict";
const voyagePanel=(()=>{
 const el=id=>document.getElementById("voyage-"+id),btn=el("start"),mode=el("mode"),names=el("names");
 let snapshot=null,pending=false,last="",menus="",session="",running=false;
 const status={idle:"等待出发",running:"推进中",complete:"清理完成，已存档",withdrawn:"已撤回",victory:"原版胜利",
   recovered:"死亡后返回",arrived:"已抵达并保存",choice:"等待选择","town-choice":"请指定下一个入口",
   "world-choice":"请检查世界地图上的入口","recall-interrupted":"召回中断",fault:"执行失败",manual:"玩家接管",
   paused:"已暂停","time-limit":"楼层达到耗时上限","exit-choice":"有多个跨区入口","save-unconfirmed":"存档待确认"};
 const goals=()=>names.value.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
 function edit(open){
   el("editor").hidden=!open;
   el("route").textContent=open?"收起路线":"规划路线";
   el("route").setAttribute("aria-expanded",String(open));
 }
 function refresh(){
   const s=snapshot||{},d=s.campaign||{},ro=!!s.offline;
   btn.hidden=el("route").hidden=ro;
   btn.disabled=pending||running||s.phase!=="ready"||!!s.fault||!s.player?.name;
   const travel=s.zone==="wilderness"||s.zone?.startsWith("town-");
   btn.textContent=pending?"正在发送":running?"远征中":goals().length?"执行路线":travel?"选择目的地":mode.value==="return"?"清理并返回":"清理当前区域";
   for(const input of el("editor").querySelectorAll("button,textarea,select"))input.disabled=pending||running;
   el("add").disabled=pending||running||!el("point").value;
   el("replay").hidden=!d.replay||running;
 }
 el("route").onclick=()=>edit(el("editor").hidden);
 el("point").onchange=names.oninput=mode.onchange=refresh;
 el("add").onclick=()=>{
   if(!el("point").value||goals().length>=12)return;
   names.value=[...goals(),el("point").value].join("\n");refresh();
 };
 el("reset").onclick=()=>{names.value="";mode.value="clear";refresh()};
 btn.onclick=async()=>{
   if(btn.disabled||!snapshot)return;
   const destinations=goals();
   if(!destinations.length&&(snapshot.zone==="wilderness"||snapshot.zone?.startsWith("town-")||mode.value==="arrive")){
     edit(true);warn("请选择一个入口并加入路线");return;
   }
   pending=true;refresh();
   try{
     const res=await fetch("/api/panel",{method:"POST",headers:{"Content-Type":"application/json","X-AI-Panel":"1"},
       body:JSON.stringify({cmd:"campaign",op:"start",session:snapshot.session,rev:snapshot.rev,mode:mode.value,destinations})});
     const data=await res.json();
     if(!res.ok)throw Error(data.error||"远征没有启动");
     running=true;edit(false);
   }catch(e){warn(e.message)}
   finally{pending=false;refresh()}
 };
 return {update(s,view,history){
   const d=s.campaign,box=document.getElementById("voyage");
   box.hidden=!d||history||![0,1,8].includes(view)||(!s.player?.name)||!!s.offline&&!d.replay;
   if(box.hidden)return;
   if(session!==s.session){last="";session=s.session;menus="";names.value="";mode.value="clear";edit(false)}
   snapshot=s;running=!!d.running;
   const points=[...new Set((Array.isArray(s.map?.points)?s.map.points:[]).filter(p=>p.crossZone||s.zone==="wilderness"&&[">","<"].includes(p.symbol)).map(p=>p.name))];
   const key=points.join("\n");
   if(menus!==key||!el("point").options.length){
     menus=key;
     el("point").replaceChildren(new Option("选择已发现的入口",""),...points.map(t=>new Option(t,t)));
   }
   const id=d.id+"-"+d.result;
   if(last!==id){
     last=id;
     if(d.id&&!running)names.value=(d.remaining||[]).join("\n");
     if(d.id&&!running&&!goals().length)mode.value="clear";
     el("times").replaceChildren(...(d.areas||[]).filter(v=>v.first!=null).map(v=>{
       const pill=document.createElement("small");pill.textContent=v.area+"　首次清完 "+v.first.toFixed(2)+" 秒";return pill;
     }));
   }
   const seconds=running?Math.max(0,(Date.now()-d.started)/1000):d.seconds;
   el("status").textContent=(s.offline?"只读回顾":status[d.result]||reasons[d.result]||d.result||"")+
    (seconds==null?"":" · "+seconds.toFixed(2)+" 秒")+(d.error?" · "+d.error:"");
   if(d.overload){
    const v=d.overload, f=v.forecast, pair=v.actual||[f.load,f.maxLoad];
    el("status").textContent+=" · "+v.name+" · "+pair.join("/")+" · 超重 "+(pair[0]-pair[1]);
   }
   refresh()
 }}
})();
