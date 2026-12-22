"use strict";
const fitting=(()=>{
 const names={str:"力量",dex:"敏捷",con:"体质",mag:"魔法",wil:"意志",cun:"灵巧",lck:"幸运",maxLoad:"负重上限",max_encumber:"额外负重上限",
  max_life:"生命上限",life_regen:"生命回复",healing_factor:"治疗系数",die_at:"死亡阈值",global_speed:"全局速度",movement_speed:"移动速度加成",
  armor:"护甲",hardiness:"护甲硬度",defense:"闪避",rangedDefense:"远程闪避",physicalSave:"物理豁免",spellSave:"法术豁免",mentalSave:"精神豁免",
  fatigue:"疲劳",ignore_direct_crits:"直接暴击减免",physicalPower:"物理强度",spellPower:"法术强度",mindPower:"精神强度",mindCrit:"精神暴击",
  spellCrit:"法术暴击",spellSpeed:"施法速度",mindSpeed:"精神速度",accuracy:"基础命中",weaponDamage:"武器伤害",weaponAccuracy:"武器命中",
  weaponAPR:"武器破甲",weaponSpeed:"武器行动耗时系数",weaponCrit:"武器暴击",offhandDamage:"副手伤害",offhandAccuracy:"副手命中",
  "item.capacity":"弹药容量","item.range":"武器射程","item.shots_left":"剩余弹药","item.apr":"装备破甲","item.physcrit":"装备暴击",
  "item.dam":"装备威力","item.physspeed":"装备耗时系数","mod.ammo_reload_speed":"装填速度","mod.combat_armor":"装备护甲",
  "mod.combat_physcrit":"装备物理暴击","mod.combat_def":"装备闪避","mod.combat_atk":"装备命中",max_mana:"法力上限",max_stamina:"耐力上限",max_psi:"灵能上限"};
 Object.assign(names,{moveCost:"移动耗时系数",seeStealth:"侦测潜行",seeInvisible:"侦测隐形",critMultiplier:"通用暴击倍率（%）",
  offhandSpeed:"副手耗时系数",offhandCrit:"副手暴击",offhandAPR:"副手破甲"});
 const prefixes={mod:"加成",item:"装备",resist:"有效抗性",delta:"差值",cap:"抗性上限",penetration:"有效抗性穿透",
  affinity:"伤害亲和",flat:"固定减伤",increase:"有效增伤"};
 const types={PHYSICAL:"物理",FIRE:"火焰",COLD:"寒冷",LIGHTNING:"闪电",ACID:"酸性",NATURE:"自然",BLIGHT:"枯萎",LIGHT:"光明",DARKNESS:"黑暗",ARCANE:"奥术",MIND:"精神",TEMPORAL:"时空",all:"全属性"};
 const groups={burst_on_crit:"暴击爆发",burst_on_hit:"命中爆发",melee_project:"近战附加",ranged_project:"远程附加",resists_pen:"抗性穿透",inc_damage:"增伤",resists:"抗性加成",damage_affinity:"伤害亲和"};
 Object.assign(names,{launcherReady:"主手弹药匹配",max_air:"空气上限",max_vim:"活力上限",max_positive:"正能量上限",
  max_negative:"负能量上限",max_soul:"灵魂上限",max_hate:"仇恨上限",max_equilibrium:"失衡上限",
  mana_regen:"法力回复",stamina_regen:"耐力回复",psi_regen:"灵能回复",combat_critical_power:"暴击伤害加成",
  stun_immune:"眩晕与冰冻免疫",disarm_immune:"缴械免疫",pin_immune:"定身免疫",knockback_immune:"击退免疫",
  blind_immune:"失明免疫",silence_immune:"沉默免疫",confusion_immune:"混乱免疫",poison_immune:"中毒免疫"});
 const risks={script:"装备脚本",set:"套装联动",talents:"赋予技能",proc:"主动或触发效果"};
 let key="",choice="";
 const label=k=>names[k]||k.split(".").map(x=>prefixes[x]||groups[x]||types[x]||names[x]||x).join(" · ");
 function present(data,player){
  const w=data.loadDetail,gear=list(player.gear).filter(o=>o.counted&&!o.worn&&o.weight>0).sort((a,b)=>b.weight-a.weight);
  const options=data.items.map((v,i)=>'<option value="'+i+'">'+h(v.name)+(v.position?' · 第 '+v.position+' 槽 · '+h(v.replaces||"空槽"):'')+(v.forecast.overBy?'　· 超重 '+num(v.forecast.overBy):'')+'</option>').join("");
  const bag='<details><summary>查看计重的随身物品</summary>'+gear.map(o=>row(o.name,num(o.weight,2))).join("")+'</details>';
  const overview=row("当前负重",num(data.load)+" / "+num(data.maxLoad))+row("穿戴 · 快捷栏 · 背包",[w.worn,w.swap,w.pack].map(x=>num(x,2)).join(" · "))+row("转化盒内 · 不计重",num(w.chest,2));
  $("fitting").innerHTML=box("换装模拟器",'<div class="fit-grid"><div>'+overview+bag+
   (options?'<select id="fit-choice" aria-label="选择试穿物品">'+options+'</select><div id="fit-forecast"></div>':empty("没有符合条件的装备"))+
   '</div><div id="fit-changes"></div></div>',"只读试穿 · 不消耗行动");
  if(!options)return;
  const menu=$("fit-choice");
  const id=v=>v.ref+"/"+(v.position||1);
  menu.value=String(Math.max(0,data.items.findIndex(v=>id(v)===choice)));
  menu.onchange=()=>{
   const v=data.items[+menu.value],f=v.forecast;
   choice=id(v);
   const notices=list(v.conditional).filter(k=>k!=="ammunition").map(k=>risks[k]||k);
   const caution=v.partial?"仅显示装备加成差值，角色面板无法完整推算":list(v.conditional).includes("ammunition")?"主手缺少匹配的弹药，无法射击":notices.length?notices.join("、")+"需换装后复核":"静态面板预测，战斗触发效果另计";
   $("fit-forecast").innerHTML='<div class="fit-msg muted">'+h("替换 "+(v.replaces||"空槽"))+'</div>'+
    row("保留旧装",num(f.keep)+" / "+num(f.maxLoad))+(f.retire==null?"":row("转化旧装",num(f.retire)+" / "+num(f.maxLoad)))+
    '<div class="row"><b>预计负重</b>'+badge(num(f.load)+" / "+num(f.maxLoad)+(f.overBy?"　超重 "+num(f.overBy)+" · 需决策":"　剩余 "+num(f.maxLoad-f.load)),f.overBy?"red":"green")+'</div>'+
    '<small class="muted">'+h(caution)+'</small>';
   const scalar=x=>typeof x==="boolean"?(x?"是":"否"):num(x,3);
   const delta=(a,b)=>typeof a==="number"&&typeof b==="number"?(b>a?"+":"")+num(b-a,3):"—";
   const entries=Object.entries(v.changes).sort(([a],[b])=>Number(a.includes("."))-Number(b.includes("."))||a.localeCompare(b));
   $("fit-changes").innerHTML=entries.length?table(["属性","当前","预计","变化"],entries.map(([k,[x,y]])=>[label(k),scalar(x),scalar(y),delta(x,y)])):empty("可比较属性无变化");
  };
  menu.onchange();
 }
 async function update(s,enabled){
  const el=$("fitting");
  el.hidden=!enabled;
  if(!enabled){key="";return}
  if(s.phase!=="ready"||s.campaign?.running){
   key="";
   el.innerHTML=box("换装模拟器",empty("等待角色停稳后再试穿"));
   return;
  }
  const revision=s.session+"/"+s.rev;
  if(key===revision)return;
  key=revision;
  try{
   const res=await fetch("/api/panel",{method:"POST",headers:{"Content-Type":"application/json","X-AI-Panel":"1"},
    body:JSON.stringify({cmd:"simulate",session:s.session,rev:s.rev})});
   const data=await res.json();
   if(key!==revision)return;
   if(!res.ok)throw Error(data.error);
   present(data,s.player);
  }catch(e){if(key===revision)el.innerHTML=box("换装模拟器",empty(h(e.message)))}
 }
 return {update,label};
})();
