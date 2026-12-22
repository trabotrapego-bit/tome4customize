"""Validate declarative tactics before sending a single batch to the engine."""
import json
import math
import re
from pathlib import Path

FOLDER=Path(__file__).resolve().parent/"policies"
PERCENT={"hpBelow","hpAbove","rawHpAbove","rawHpBelow","foeAbove","foeBelow"}
THRESHOLDS={"stamina","ammo","minRange","maxRange","minEnemyDistance","foes","maxFoes","cluster",
            "minRank","maxRank","minStep","maxStep","shieldBelow","foeShieldBelow","minReflect","maxReflect"}
FLAGS={"marked","noShield","boss","lineBlocked"}
EFFECTS={"effect","without","targetEffect","targetWithout"}
TALENTS={"known","ready","active"}
SPECIAL={"@tumble","@ghostwalk","@disengage","@healing","@regeneration","@shield","@cleanse","@wild","@manasurge","@reload","@approach","@melee",
         "@retreat","@cover","@circle","@guard","@screen","@sidestep","@flank","@withdraw","@kite","@wait","@swap","@item","@stop"}
TARGETS={"focus","nearest","weakest","wounded","strongest","boss","farthest","cluster","ally","golem"}
ID=r"T_[A-Z0-9_:]+"
EFFECT=r"EFF_[A-Z0-9_]+"
ACTION={"skill","when","prefer","target","self","distance","rangeSkill","item","avoidFriends","avoidLine","clearTerrain","searchCells","friendBuffer","radius","aimCone"}
RULE=ACTION|{"label","disabled","interrupt","once","interval","combo","cancelWhen","recover","maxUses","onProjectile"}
PLANS=("plan","bossPlan")


def check(ok,message):
    if not ok:raise ValueError(message)


def number(x,lo=0,hi=1000000):
    return type(x) in (int,float) and lo<=x<=hi and math.isfinite(x)


def string(x,pattern=None):
    return isinstance(x,str) and 0<len(x)<=160 and (not pattern or re.fullmatch(pattern,x))


def skill(x):
    return string(x) and (x in SPECIAL or re.fullmatch(ID,x))


def conditions(w,path,depth=0):
    check(depth<=8 and isinstance(w,dict),path+" 条件须为对象，最多嵌套 8 层")
    if depth:check(w,path+" 子条件不能为空")
    for k,v in w.items():
        p=path+"."+k
        if k in ("all","any"):
            check(isinstance(v,list) and 1<=len(v)<=32,p+" 须为 1～32 个条件")
            for i,test in enumerate(v):conditions(test,f"{p}[{i+1}]",depth+1)
            continue
        if k=="not":
            conditions(v,p,depth+1)
            continue
        if k in PERCENT and number(v,0,1):continue
        if k in ("minSummons","maxSummons") and type(v)==int and 0<=v<=1000:continue
        if k in ("minAdjacentFoes","maxAdjacentAllies") and type(v)==int and 0<=v<=8:continue
        if k in THRESHOLDS and number(v):continue
        if k in FLAGS and type(v)==bool:continue
        if k in EFFECTS and string(v,EFFECT):continue
        if k in TALENTS and string(v,ID):continue
        if k in ("name","unitType","subtype","weapon") and string(v):continue
        if k=="last" and skill(v):continue
        if k in ("used","recentLoss"):
            field="skill" if k=="used" else "min"
            check(isinstance(v,dict) and set(v)=={field,"within"} and type(v["within"])==int
                  and 1<=v["within"]<=64 and (skill(v[field]) if k=="used" else number(v[field],0,1)),
                  p+" 请指定 "+field+" 和 1～64 的 within")
            continue
        if k in ("resource","resist","cooldown","effectTurns","targetTurns"):
            pattern={"resource":r"[a-z][a-z0-9_]*","resist":r"[A-Z][A-Z0-9_]*","cooldown":ID}.get(k,EFFECT)
            check(isinstance(v,dict) and v,p+" 需要名称和范围")
            for name,span in v.items():
                check(string(name,pattern) and isinstance(span,dict) and span,p+" 键或范围无效")
                for field,n in span.items():
                    if k=="resource" and name=="gems":
                        check(field in ("min","max") and type(n)==int and 0<=n<=1000000,
                              p+" 宝石按实际数量判断，请使用 min 或 max 和非负整数")
                    ok=(field in ("min","max") and number(n,-1e6)) or (
                        k=="resource" and field in ("minPct","maxPct") and number(n,0,1))
                    check(ok,f"{p}.{name}.{field} 阈值无效")
                for suffix in ("","Pct"):
                    check(span.get("min"+suffix,-1e6)<=span.get("max"+suffix,1e6),p+" 范围上下限颠倒")
            continue
        raise ValueError("Unknown or invalid condition "+p)
    for lo,hi in (("minRange","maxRange"),("minStep","maxStep"),("minRank","maxRank"),("minReflect","maxReflect"),("foes","maxFoes")):
        check(w.get(lo,0)<=w.get(hi,1e6),path+" 范围上下限颠倒")


def action(r,path):
    check(skill(r.get("skill")),path+" 缺少技能 ID 或特殊动作")
    for k in ("self","avoidFriends","avoidLine","aimCone","clearTerrain"):
        check(type(r.get(k,False))==bool,path+"."+k+" 应为布尔值")
    if r.get("clearTerrain"):
        check((string(r["skill"],ID) or r["skill"]=="@approach" and "rangeSkill" in r)
              and not r.get("self") and not r.get("aimCone") and r.get("target") not in ("ally","golem"),
              path+" clearTerrain 需要对敌施放或按技能射程接近")
    if "searchCells" in r:
        check(r.get("clearTerrain") and r["skill"]=="@approach" and type(r["searchCells"])==int
              and 1<=r["searchCells"]<=384,path+" searchCells 需要按地形接近，范围 1～384")
    if r.get("aimCone"):
        check(string(r["skill"],ID) and not r.get("self") and not r.get("avoidFriends") and not r.get("avoidLine")
              and r.get("target") not in ("ally","golem"),path+" aimCone 需要用敌人指示锥形方向")
    if r.get("avoidLine"):
        check(string(r["skill"],ID) and not r.get("self") and r.get("target") not in ("ally","golem"),
              path+" avoidLine 只能用于对敌的直线法术")
    if "friendBuffer" in r:
        check(r.get("avoidLine") and type(r["friendBuffer"]) is int and 1<=r["friendBuffer"]<=4,
              path+" friendBuffer 需配合 avoidLine，取值 1～4 格")
    check(isinstance(r.get("target","focus"),str) and r.get("target","focus") in TARGETS,path+" 选敌方式无效")
    if "prefer" in r:
        prefs=r["prefer"]
        check(isinstance(prefs,list) and 1<=len(prefs)<=8 and not r.get("self"),
              path+" prefer 需要 1～8 项选敌条件，不能用于自身")
        for i,pref in enumerate(prefs,1):
            check(pref,path+" prefer 不能包含空条件")
            conditions(pref,f"{path}.prefer[{i}]")
    for k in ("distance","radius"):
        if k in r:check(type(r[k])==int and 1<=r[k]<=30,path+"."+k+" 需要 1～30")
    if r["skill"]=="@item":check(string(r.get("item")),path+" 使用物品须提供准确名称")
    else:check("item" not in r,path+" item 仅用于 @item")
    if "rangeSkill" in r:
        check(r["skill"] in ("@approach","@kite") and string(r["rangeSkill"],ID),
              path+" rangeSkill 用于接近或保持距离，需要原版技能 ID")
    if r["skill"]=="@kite":check("distance" in r or "rangeSkill" in r,path+" @kite 需要 distance 或 rangeSkill")
    conditions(r.get("when",{}),path+".when")


def validate(plan):
    check(isinstance(plan,dict) and not set(plan)-{"name","subclass","stall","rules","scope","pursue","rest","skipTargets"},"方案字段无效")
    if "skipTargets" in plan:
        check(isinstance(plan["skipTargets"],list) and 1<=len(plan["skipTargets"])<=16,
              "skipTargets 需要 1～16 个排除条件")
        for i,when in enumerate(plan["skipTargets"],1):
            check(when,"排除条件不能为空")
            conditions(when,f"skipTargets[{i}]")
    if "rest" in plan:
        cfg=plan["rest"]
        check(isinstance(cfg,dict) and cfg and not set(cfg)-{"life","stamina","mana"},"rest 字段无效")
        for name,v in cfg.items():
            check(number(v,.9 if name=="life" else .3,1),"rest."+name+" 阈值无效")
    check(type(plan.get("pursue",0))==int and 0<=plan.get("pursue",0)<=16,"pursue 需要 0～16")
    check(all(string(plan.get(k)) for k in ("name","subclass")),"请填写方案名称和子职业")
    check(plan.get("scope","all") in ("normal","all"),"scope 只能是 normal 或 all")
    stall=plan.get("stall",18)
    check(type(stall)==int and 4<=stall<=150,"stall 需要 4～150")
    check(isinstance(plan.get("rules"),list) and 1<=len(plan["rules"])<=128,"需要 1～128 条规则")
    for i,r in enumerate(plan["rules"],1):
        path=f"规则 {i}"
        check(isinstance(r,dict) and not set(r)-RULE and string(r.get("label")),path+" 标签或字段无效")
        for k in ("disabled","once","interrupt","recover","onProjectile"):
            check(type(r.get(k,False))==bool,path+"."+k+" 应为布尔值")
        if r.get("onProjectile"):
            check(r.get("self") and string(r.get("skill"),ID) and not r.get("combo") and not r.get("recover"),
                  path+" 投射物防护仅支持单一瞬发自用技能")
        if r.get("recover"):
            check((r.get("self") and string(r.get("skill"),ID)) or
                  r.get("skill") in ("@cleanse","@healing","@shield","@regeneration","@wild","@manasurge"),
                  path+" 战后恢复仅支持自用技能和防御铭文")
        check(type(r.get("interval",0))==int and 0<=r.get("interval",0)<=10000,path+" 间隔无效")
        if "maxUses" in r:
            check(type(r["maxUses"])==int and 1<=r["maxUses"]<=10000 and not r.get("once"),
                  path+" maxUses 需要 1～10000，不能同时选择 once")
        if "combo" in r:
            check(not (set(r)&(ACTION-{"when","target"})) and not r.get("interrupt"),path+" 连招和单次动作字段冲突")
            check(isinstance(r["combo"],list) and 1<=len(r["combo"])<=16,path+" 连招需要 1～16 步")
            action({"skill":"@wait","target":r.get("target","focus"),"when":r.get("when",{})},path)
            conditions(r.get("cancelWhen",{}),path+".cancelWhen")
            for j,step in enumerate(r["combo"],1):
                prefix=f"{path} 第 {j} 步"
                check(isinstance(step,dict) and not set(step)-(ACTION|{"optional"}) and type(step.get("optional",False))==bool,
                      prefix+" 步骤无效")
                action(step,prefix)
        else:
            check("cancelWhen" not in r,path+" cancelWhen 仅用于连招")
            action(r,path)
    check(any(not r.get("disabled") for r in plan["rules"]),"至少启用一条规则")


def slug(subclass):
    return re.sub("[^a-z0-9_-]","",subclass.lower())


def preset(subclass):
    path=FOLDER/(slug(subclass)+".json")
    if path.is_file():
        p=json.loads(path.read_text(encoding="utf8"))
        if p.get("subclass")==subclass:
            battle=p.get("battle",{})
            plan=battle.get("bossPlan") or battle.get("plan")
            shared=json.loads((FOLDER/"encounters.json").read_text("utf8"))
            for key in PLANS:
                if key not in battle:continue
                rules=battle[key]["rules"]
                # Keep healing, cleansing and urgent withdrawals first.
                at=next((i for i,r in enumerate(rules) if not r.get("interrupt") or r.get("skill")=="@regeneration"),len(rules))
                rules[at:at]=[dict(r) for r in shared["protection"]]
            if plan and plan.get("scope")!="normal":
                plan.setdefault("skipTargets",[]).extend(shared["skipTargets"])
                plan["rules"].extend(shared["fallback"])
            return p
    return {}


def plans_for(subclass,profile=None):
    if profile:
        path=profile/"tactics"/("class-"+slug(subclass)+".json")
        if path.is_file():
            custom=json.loads(path.read_text("utf8"))
            if custom and all(p.get("subclass")==subclass for p in custom.values()):return custom
    default=preset(subclass).get("battle",{})
    return {k:default[k] for k in PLANS if k in default}


def verify_plans(plans,subclass):
    check(isinstance(plans,dict) and plans and not set(plans)-set(PLANS),"需要 plan 或 bossPlan")
    for key,p in plans.items():
        try:validate(p)
        except ValueError as exc:raise ValueError(key+" · "+str(exc)) from None
        check(p["subclass"]==subclass,key+" 与当前角色子职业不同")


def patrol_policy(value):
    modes=("skip","fight","ask")
    if isinstance(value,str):
        check(value in modes,"巡逻队策略应为 skip、fight 或 ask")
        return value
    check(isinstance(value,dict) and not set(value)-{"default","names"} and value.get("default") in modes,
          "巡逻队策略需要 default")
    names=value.get("names",{})
    check(isinstance(names,dict) and len(names)<=64,"巡逻队名称表无效")
    normalized={}
    for name,choice in names.items():
        check(isinstance(name,str) and 0<len(name.strip())<=120 and choice in modes,"巡逻队名称或指令无效")
        key=name.strip().lower()
        check(key not in normalized,"巡逻队名称重复")
        normalized[key]=choice
    return {"default":value["default"],"names":normalized}


def prepare(c,state,profile=None):
    if "syncSeed" in c:
        check(c["cmd"] in ("act","run") and type(c["syncSeed"])==int and 0<=c["syncSeed"]<=2147483647
              and type(c.get("rev"))==int,"同步种子需要当前版本及 0～2147483647 的整数")
    if c["cmd"] in ("act","explore","run") and ("patrol" in c or state.get("zone")=="wilderness"):
        c["patrol"]=patrol_policy(c.get("patrol","skip"))
    if c["cmd"] not in ("explore","run"):return
    if "timeoutMs" in c:check(number(c["timeoutMs"],1,3600000),"timeoutMs 超出范围")
    if "sliceMs" in c:check(number(c["sliceMs"],.5,6),"sliceMs 只接受 0.5 到 6 毫秒")
    if "burst" in c:check(type(c["burst"])==int and 8<=c["burst"]<=256,"burst 只接受 8 到 256 步")
    supported=c.get("task","explore") in ("explore","fight","floor")
    check(supported or not any(k in c for k in PLANS),"当前任务不接受战斗规则")
    if not supported:return
    for k in ("boss","usePlans"):
        check(type(c.get(k,True))==bool,k+" 应为布尔值")
    for k in ("bossSteps","rareSteps","eliteSteps"):
        check(k not in c or type(c[k])==int and c[k]>0,k+" 应为正整数")
    subclass=state.get("player",{}).get("descriptor",{}).get("subclass","")
    explicit={k:c[k] for k in PLANS if k in c}
    plans=explicit or (plans_for(subclass,profile) if c.get("usePlans",True) else {})
    if plans:
        verify_plans(plans,subclass)
        c.update(plans)
    if c.get("boss") is False:c.pop("bossPlan",None)
    if "priority" in c and not explicit and "plan" in c:
        if c.get("boss") is not False and c["plan"].get("scope")!="normal":c.setdefault("bossPlan",c["plan"])
        c.pop("plan")
