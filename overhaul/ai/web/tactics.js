"use strict";
// The editor lives outside the refreshed game-state subtree. Never replace a
// half-typed expression on an incoming snapshot.
const tacticsPanel=(()=>{
 let data=null,draft={},key="plan",index=0,identity="",error=false,skipError=false,busy=false,dirtyPlan=false;
 const el=id=>document.getElementById(id);
 const current=()=>draft[key];
 const actionName=r=>Array.isArray(r.combo)?r.combo.map(x=>x?.skill||"?").join(" → "):r.skill;
 function notice(text,fail=false){
  const node=el("t-notice");if(!node)return;
  node.textContent=text;node.className=fail?"red":"green";
 }
 function changed(){
  dirtyPlan=true;
  notice("已修改 · 尚未保存");
 }
 function starter(){
   return {name:data.subclass+" · 自定义",subclass:data.subclass,stall:18,
    rules:[{label:"暂停并等待指挥",skill:"@stop"}]};
 }
 function drawList(){
  const r=current().rules;
  el("t-list").innerHTML=r.map((a,i)=>`<button data-index="${i}" class="t-entry ${index===i?"picked":""} ${a.disabled?"off":""}" aria-pressed="${index===i}">
    <span>${String(i+1).padStart(2,"0")}</span><span><b>${h(a.label)}</b><small>${h(actionName(a))}</small></span>
    <small>${a.disabled?"已停用":a.interrupt?"优先":a.once?"一次":a.combo?"连招":""}</small></button>`).join("");
 }
 function select(i){
  const plan=current(),r=plan.rules;
  index=Math.max(0,Math.min(i,r.length-1));error=false;
  el("t-select").value=key;
  el("t-name").value=plan.name;
  el("t-stall").value=plan.stall??18;
  el("t-skip").value=JSON.stringify(plan.skipTargets||[],null,2);
  skipError=false;
  el("t-recovery").hidden=key!=="plan";
  for(const stat of ["life","stamina","mana"]){
    const value=plan.rest?.[stat];
    el("t-rest-"+stat).value=value==null?"":Number((value*100).toFixed(4));
  }
  el("t-scope").value=plan.scope||"all";
  el("t-scope").hidden=key==="bossPlan";
  el("t-mode").textContent=key==="bossPlan"?"首领与随从":draft.bossPlan?"普通战斗优先级":"规则优先级";
  el("t-number").textContent="规则 "+(index+1)+" / "+r.length;
  el("t-json").value=JSON.stringify(r[index],null,2);
  el("t-enable").textContent=r[index].disabled?"启用":"停用";
  el("t-up").disabled=index===0;el("t-down").disabled=index===r.length-1;
  el("t-remove").disabled=r.length===1;
  el("t-delete-plan").disabled=Object.keys(draft).length===1;
  drawList();
  const entry=el("t-list").querySelector(".picked");
  if(entry){
    const box=el("t-list"),dy=entry.getBoundingClientRect().top-box.getBoundingClientRect().top;
    if(dy<0||dy+entry.offsetHeight>box.clientHeight)box.scrollTop+=dy;
  }
 }
 function guard(){
  if(skipError){notice("请修复目标排除条件，或点撤销排除编辑",true);return false}
  if(error){notice("请修复当前规则的 JSON，或撤销本条编辑",true);return false}
  return !busy;
 }
 function loadPlans(plans){
  const next=structuredClone(plans);
  for(const [k,p] of Object.entries(next)){
   if(!["plan","bossPlan"].includes(k)||p?.subclass!==data.subclass||!Array.isArray(p.rules)||!p.rules.length||
       p.rules.some(r=>!r||typeof r!=="object"||Array.isArray(r)))throw Error("请导入当前职业的战术文件");
  }
  draft=next;if(!draft.plan&&!draft.bossPlan)draft.plan=starter();
  key=draft.plan?"plan":"bossPlan";select(0);
 }
 async function send(op){
  if(busy||op!=="reset"&&!guard())return;
  busy=true;
  const previous=data;
  try{
   const payload={cmd:"tactics",op,subclass:data.subclass,version:data.version,session:data.session};
   if(op!=="reset")payload.plans=draft;
   el("t-fields").disabled=true;
   const resp=await fetch("/api/panel",{method:"POST",headers:{"Content-Type":"application/json","X-AI-Panel":"1"},body:JSON.stringify(payload)});
   const next=await resp.json();
   if(previous!==data)return;
   if(!resp.ok)throw Error(next.error||"请求失败");
   if(op==="check"){notice("校验通过 · "+next.bytes+" 字节 · 未写入");return}
   data=next;dirtyPlan=false;
   if(op==="reset")loadPlans(next.plans);
   notice(op==="save"?"已保存 · 下一条新战斗或探索指令生效":"已恢复随附方案");
  }catch(e){notice(e.message,true)}
  finally{busy=false;el("t-fields").disabled=false}
 }
 function build(live){
  const skills=list(live.player?.skills).filter(t=>t.mode!=="passive");
  el("studio").innerHTML=`<article class="t-heading">
    <div class="head"><h2>${h(data.subclass)} <span class="t-dot">／</span> ${h(live.player?.name)}</h2>
    <span>${data.readonly?"回顾模式 · 可编辑草稿并导出":"按档案和子职业保存 · 正在执行的批次不变"}</span></div>
    <div class="t-toolbar"><select id="t-select" aria-label="选择方案"><option value="plan">通用方案</option><option value="bossPlan">首领专用</option></select>
    <input id="t-name" aria-label="战术名称" maxlength="160"><select id="t-scope" aria-label="应用范围"><option value="all">含首领</option><option value="normal">仅普通遭遇</option></select>
    <label>停滞上限 <input type="number" id="t-stall" min="4" max="150"> 次</label>
    <button id="t-delete-plan">移除此方案</button></div>
    <details class="hint"><summary>攻击时排除的目标</summary>
    <p>填写 JSON 条件数组，匹配任意一条就跳过该攻击目标。留空或填 [] 表示不排除。仍可使用自保、撤退和辅助动作。手动锁定的目标被排除时不会切换到另一个敌人。</p>
    <textarea id="t-skip" rows="5" style="width:100%" spellcheck="false" aria-label="排除目标条件"></textarea>
    <button id="t-skip-revert">撤销排除编辑</button></details>
    <details id="t-recovery" class="hint"><summary>战后休息阈值</summary>
    <div class="t-toolbar"><label>生命 <input id="t-rest-life" type="number" min="90" max="100" step="any" placeholder="100"> %</label>
    <label>体力 <input id="t-rest-stamina" type="number" min="30" max="100" step="any" placeholder="80"> %</label>
    <label>法力 <input id="t-rest-mana" type="number" min="30" max="100" step="any" placeholder="65"> %</label>
    <button id="t-rest-default">使用默认值</button></div>
    <p>任一启用资源低于阈值就尝试休息。留空使用默认值。生命可设 90～100，体力和法力可设 30～100。带负面效果的伤势仍会触发休息。</p></details></article>
    <fieldset id="t-fields" class="t-layout">
    <article><div class="head"><h2 id="t-mode">执行顺序</h2><span>从上到下 · 优先规则先执行</span></div>
    <div id="t-list"></div><div class="t-toolbar t-border"><button id="t-up">↑ 上移</button><button id="t-down">↓ 下移</button>
    <button id="t-enable">停用</button><button id="t-dup">复制</button><button id="t-remove">删除</button></div></article>
    <article><div class="head"><h2 id="t-number"></h2><span id="t-active"></span></div>
    <div class="t-toolbar"><select id="t-skill" aria-label="新规则动作"><optgroup label="已学主动与持续技能">${skills.map(t=>`<option value="${h(t.id)}">${h(t.name)} · ${h(t.id)}</option>`).join("")}</optgroup>
    <optgroup label="通用操作">${Object.entries({"@melee":"近战","@retreat":"后退","@cover":"躲入掩体","@sidestep":"侧移避弹","@disengage":"选落点脱离","@tumble":"瞬时翻滚脱离","@ghostwalk":"幽灵行走脱离","@screen":"与召唤物换位","@guard":"换位保护友军","@circle":"沿安全邻格转位","@flank":"避开友军射击","@withdraw":"撤回上一层","@kite":"保持距离","@approach":"接近","@healing":"治疗","@shield":"护盾","@regeneration":"恢复","@manasurge":"法力涌动","@cleanse":"解控","@wild":"野性减伤","@reload":"装填","@swap":"切换武器","@wait":"等待","@item":"使用物品","@stop":"暂停指挥"}).map(([k,v])=>`<option value="${k}">${v} · ${k}</option>`).join("")}</optgroup></select><button id="t-add">插入规则</button><button id="t-combo">插入连招</button></div>
    <textarea id="t-json" spellcheck="false" aria-label="当前规则 JSON"></textarea>
    <div class="t-toolbar"><button id="t-revert">还原本条</button><button id="t-format">格式化</button><span class="muted">规则与动作使用 JSON</span></div>
    <details class="hint"><summary>条件、选敌与资源速查</summary><p>多个条件同时生效。用 all、any、not 组合。hpBelow 和 foeBelow 使用 0 到 1 的比例，minRange、maxRange 是距离，foes 是最低敌人数。</p>
    <p>贴身范围按自身周围八格计算。minAdjacentFoes 是最低可见敌人数，maxAdjacentAllies 是最多可见友方和中立单位数。设置为 2 和 0 可把横扫留给无人协防的围攻。</p>
    <p>设置 onProjectile 和 self 均为 true，可在已发现投射物、没有可见敌人且有安全落点时先用一次瞬发防护。只支持单个主动技能，施放后重新判断侧移条件。</p>
    <p>minSummons、maxSummons 只计当前可见的自身召唤物。用 resource.soul.min 保留所需的灵魂。hpBelow、hpAbove 包含可用的负生命区间。rawHpBelow、rawHpAbove 直接按当前生命除以最大生命判断，可让亡灵在生命归零前提早恢复。</p>
    <p>minEnemyDistance 要求每名可见敌人都达到指定距离。aimCone 为 true 时只适用于从自身发出的锥形技能，沿可见敌人的方向在原半径内瞄准。</p>
    <p>target 可选 focus、nearest、weakest、wounded、boss、cluster、ally 或 golem。self 为 true 时对自己使用。avoidFriends 为 true 时排除爆炸范围内的自己和可见友军。向敌人施放直线法术时，可加 avoidLine 为 true，跳过可见友军挡住的射线或飞弹。friendBuffer 设为 1 至 4 格，按飞弹在途回合给友军留出移动空间。clearTerrain 为 true 时排除被可见地形挡住的射线。@approach 配合 rangeSkill 和 clearTerrain 可绕墙寻找射击位置，searchCells 设为 1 至 384 格。@screen 可与正后方或斜后方、生命至少 65% 的自有召唤物换位，排除炼金傀儡。@guard 通过原版移动换到友军身前，只在两格外有敌人且队友身旁仅此一敌时尝试。@flank 只在本轮射线受阻时尝试侧移。</p>
    <p>在单个动作内用 prefer 按顺序设定 1～8 组选敌条件，如 [{"name":"skeleton mage","maxRange":1},{"marked":true}]。同组或均未命中时使用 target 的规则。保留射程、when 和友伤限制。</p>
    <p>minReflect 和 maxReflect 对应可见护盾的反射百分数。maxReflect 设为 0 可避开反射盾。炼金宝石按数量判断，例如 {"resource":{"gems":{"min":5}}}。</p>
    <p>可用资源　${h(Object.keys(live.player?.resources||{}).join(" · "))}</p>
    <pre>${h(JSON.stringify({when:{any:[{hpBelow:0.6},{recentLoss:{within:3,min:0.25}}]},skill:"@healing",label:"受创治疗",interrupt:true},null,2))}</pre>
    <p>maxUses 限制本场使用次数。一次连招成功启动后只计一次，失败的尝试不占次数。请与 once 二选一。</p>
    <p>@approach 和 @kite 可设置 rangeSkill，例如 T_SHOOT。每次走位读取当前技能射程，distance 可额外限制目标距离。</p>
    <p>连招按 combo 数组执行。optional 为 true 的步骤可以略过。用 cancelWhen 设置中止条件。interval 限制触发间隔，once 限制每场只触发一次。</p></details></article></fieldset>
    <article class="t-bottom"><div class="t-toolbar">
    <button id="t-save" class="main">保存战术</button><button id="t-check">校验</button><button id="t-reset">恢复默认</button>
    <button id="t-read">重新载入</button><button id="t-import">导入</button><input hidden type="file" id="t-file" accept=".json">
    <button id="t-export">导出 JSON</button><span role="status" id="t-notice"></span></div></article>`;
  for(const id of ["t-save","t-check","t-reset"])el(id).disabled=!!data.readonly;

  let undo;
  function choose(i){select(i);undo=structuredClone(current().rules[index])}
  function click(id,fn){el("t-"+id).onclick=fn}
  function mutate(fn){if(!guard())return;const i=fn(current().rules);choose(i);changed()}
  el("t-list").onclick=e=>{const b=e.target.closest("[data-index]");if(b&&guard())choose(+b.dataset.index)};
  el("t-json").oninput=()=>{
   try{
    const value=JSON.parse(el("t-json").value);
    if(!value||typeof value!=="object"||Array.isArray(value))throw Error("请填写一条规则");
    current().rules[index]=value;error=false;drawList();changed();
    el("t-enable").textContent=value.disabled?"启用":"停用";
   }catch(e){error=true;dirtyPlan=true;notice(e.message,true)}
  };
  el("t-select").onchange=e=>{
   if(!guard()){e.target.value=key;return}
   key=e.target.value;
   if(!current()){
    draft[key]=structuredClone(draft.plan||draft.bossPlan||starter());
    draft[key].name=data.subclass+(key==="bossPlan"?" · 首领":" · 通用");
    delete draft[key].scope;changed();
   }
   choose(0);
  };
  el("t-name").oninput=e=>{current().name=e.target.value;changed()};
  el("t-stall").oninput=e=>{current().stall=Number(e.target.value);changed()};
  el("t-skip").oninput=e=>{
    try{
      const list=JSON.parse(e.target.value.trim()||"[]");
      if(!Array.isArray(list)||list.length>16||list.some(v=>!v||typeof v!=="object"||Array.isArray(v)||!Object.keys(v).length))
        throw Error("排除目标需要 0 到 16 个非空条件对象");
      if(list.length)current().skipTargets=list;else delete current().skipTargets;
      skipError=false;changed();
    }catch(ex){skipError=true;dirtyPlan=true;notice(ex.message,true)}
  };
  click("skip-revert",()=>{
    el("t-skip").value=JSON.stringify(current().skipTargets||[],null,2);
    skipError=false;notice("已恢复最近一次有效的排除条件");
  });
  for(const stat of ["life","stamina","mana"]){
    el("t-rest-"+stat).oninput=e=>{
      const plan=current();
      if(e.target.value===""){
        if(plan.rest){delete plan.rest[stat];if(!Object.keys(plan.rest).length)delete plan.rest}
      }else{
        plan.rest??={};plan.rest[stat]=Number(e.target.value)/100;
      }
      changed();
    };
  }
  click("rest-default",()=>{
    delete current().rest;
    for(const stat of ["life","stamina","mana"])el("t-rest-"+stat).value="";
    changed();
  });
  el("t-scope").onchange=e=>{current().scope=e.target.value;changed()};
  click("delete-plan",()=>mutate(()=>{delete draft[key];key=draft.plan?"plan":"bossPlan";return 0}));
  click("revert",()=>{current().rules[index]=structuredClone(undo);choose(index);changed()});
  click("format",()=>{if(guard())select(index)});
  click("enable",()=>mutate(r=>{r[index].disabled=!r[index].disabled;return index}));
  click("dup",()=>mutate(r=>{r.splice(index+1,0,structuredClone(r[index]));return index+1}));
  click("remove",()=>mutate(r=>{r.splice(index,1);return index}));
  for(const [id,d] of [["up",-1],["down",1]])click(id,()=>mutate(r=>{
    const j=index+d;[r[index],r[j]]=[r[j],r[index]];return j;
  }));
  for(const id of ["add","combo"])click(id,()=>mutate(r=>{
    const skill=el("t-skill").value,action={skill};
    if(skill==="@kite")action.distance=4;
    if(skill==="@item")action.item="";
    const next=id==="combo"?{label:"新连招",combo:[action,{skill:"@melee",optional:true}]}:{label:"新规则",...action};
    r.splice(index+1,0,next);return index+1;
  }));
  click("save",()=>send("save"));
  click("check",()=>send("check"));
  click("reset",async()=>{
   if(confirm("恢复这个子职业的随附战术？已保存的自定义版本将被替换。")){await send("reset");choose(index)}
  });
  click("read",()=>{if(!dirtyPlan||confirm("重新载入会丢弃未保存的修改，继续吗？"))identity=""});
  click("import",()=>el("t-file").click());
  el("t-file").onchange=async e=>{
    try{
     const file=e.target.files[0];if(!file)return;
     if(file.size>262144)throw Error("导入文件超过 256 KB");
     const value=JSON.parse(await file.text());
     if(value?.battle){
      const source=value.battle;
      loadPlans(Object.fromEntries(["plan","bossPlan"].filter(k=>source[k]).map(k=>[k,source[k]])));
     }else loadPlans(value);
     choose(0);changed();
    }catch(err){notice(err.message,true)}finally{e.target.value=""}
  };
  click("export",()=>{
    if(!guard())return;
    const a=document.createElement("a");
    a.download=data.subclass+"-tactics.json";
    a.href=URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)],{type:"application/json"}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  });
  loadPlans(data.plans);choose(0);dirtyPlan=false;
  notice(data.readonly?"当前展示档案配置 · 历史选招请查看时间线":"就绪 · 修改后请先校验");
 }
 return async live=>{
   const id=live.run+"-"+live.session+"-"+live.player?.descriptor?.subclass;
   if(!live.player?.descriptor?.subclass){
     el("studio").textContent="进入角色后可编辑战术";identity="";return
   }
   if(identity!==id){
     const result=await api("tactics");
     data=result;build(live);identity=id;
   }
   const last=live.cost?.[live.cost?.latest||"boss"];
   el("t-active").textContent=last?"最近执行　"+last.label+(last.target?" · 目标 "+last.target:""):"等待战斗";
 };
})();
