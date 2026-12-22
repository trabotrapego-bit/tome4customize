"""Reconcile real-clock itineraries and replay the local player history, offline."""
from collections import Counter,defaultdict
from contextlib import closing
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
from checkpoints import ROOT,HERE,atomic,locate,read,now

WORK=ROOT/".win"/"ai"
# A shot may resolve after further actions. Only direct single-target archery
# techniques have an intended defender here. Damage packets are not arrows.
SHOT_SELECT="""
WITH aims AS MATERIALIZED (
  SELECT session, data->>'decision' AS decision, data->>'skill' AS skill,
         data->>'targetUnit' AS target, data->>'name' AS intended,
         data->>'targetX' AS tx, data->>'targetY' AS ty
  FROM events WHERE kind='tactic' AND data->>'skill' IN
      ('T_SHOOT','T_STEADY_SHOT','T_HEADSHOT','T_PIN_DOWN')
)
SELECT s.run,s.session,s.seq,s.action,s.zone,s.depth,a.decision,a.skill,
       s.data->>'projectile' AS projectile,a.target,a.intended,a.tx,a.ty,
       s.data->>'unit' AS defender,s.data->>'name' AS resolved,
       s.data->>'x' AS x,s.data->>'y' AS y,s.data->>'hit' AS hit,s.data->>'crit' AS crit,
       CASE WHEN a.target IS NULL OR s.data->>'unit' IS NULL THEN 'unverified'
            WHEN a.target=s.data->>'unit' THEN 'same' ELSE 'other' END AS outcome
FROM events s JOIN aims a ON a.session=s.session AND a.decision=s.data->>'launch'
    AND a.skill=s.data->>'skill'
WHERE s.kind='shot' AND s.data->>'src'='player'
"""

def describe_shot(q,stats):
    stats["shotChecks"]+=1
    stats["shotHits"]+=int(bool(q["hit"]))
    outcome=q["outcome"]
    if outcome=="unverified":stats["shotUnverified"]+=1
    elif outcome=="other":stats["shotOther"]+=1
    def actor(name,key,x,y):
        return (name or "?")+(" #"+key if key else "")+(f" ({x},{y})" if x is not None else "")
    aim=actor(q["intended"],q["target"],q["tx"],q["ty"])
    contact=actor(q["resolved"],q["defender"],q["x"],q["y"])
    label={"other":"实际目标改变","same":"目标一致","unverified":"目标编号缺失"}[outcome]
    hit=("暴击" if q["crit"] else "命中") if q["hit"] else "未命中"
    return "redirect" if outcome=="other" else "aim",label,f'{q["skill"]} · 瞄准 {aim} → 结算 {contact} · {hit} · 决策 {q["decision"]}'

CLOCK=["wall","gameBatch","localOther","tool","human","estimatedCodex","unassigned"]
RISKS={"air","passage-risk","passage-blocked","passage-review","unseen-hit","low-life","impaired","frozen","unsafe","projectile","withdraw","policy-stop",
       "route-loop","combat-loop","tactics","weapon-unavailable","time-limit","encumbered","error","death"}
GEAR={"pickup":"拾取","wear":"穿戴","takeoff":"卸下","keep":"保留","recycle":"转化","extract":"提取宝石","carve":"制作炼金宝石","transfer":"转交队友","store":"暂存"}

def num(x):return round(float(x or 0),2)
def when(t):return datetime.fromtimestamp(t/1000,tz=now().tzinfo).isoformat(timespec="milliseconds")
def area(row):return str(row["zone"])+":"+str(row["depth"])
def wall(start,end):return (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()

def with_origin(book,profile):
    # Derive this at reporting time only. The live route planner must not
    # infer anything about maps or opponents from the private save archive.
    info=read(WORK/profile/"origin.json",{})
    if info and info.get("name","").casefold()!=book["name"].casefold():
        raise ValueError("续档角色和远征记录不一致")
    return dict(book,archivedLevels=info.get("archivedLevels",[]))

def route(file,book,returns):
    r=read(file)
    sid=r["session"]
    clock={k:r.get(k,0) for k in CLOCK}
    received=returns.get(sid+"-"+r["id"])
    if received and r["calls"][-1]["done"]-1<=received<=r["calls"][-1]["done"]+30000:
        actual=(received-r["sent"])/1000
        clock["tool"]+=actual-clock["wall"]
        clock["wall"]=actual
    else:received=None
    assert abs(clock["wall"]-sum(clock[k] for k in CLOCK[1:]))<.005,(file,clock)
    history=book["history"]
    part=history[r["startIndex"]:r["endIndex"]]
    assert all(v["session"]==sid for v in part)
    deaths=sum(h["end"]["area"].startswith("eidolon-plane:") and not h["area"].startswith("eidolon-plane:") for h in part)
    versions=list(dict.fromkeys(v.get("controller",v["build"])[:10] for v in r["calls"]))
    status="recovered" if deaths and r["result"]=="complete" else r["result"]
    seen={h["area"] for h in history[:r["startIndex"]] if h["op"] in ("clear","floor") and h.get("actions")}
    seen.update(book.get("archivedLevels",()))
    segments=[]
    for w in r["segments"]:
        v={k:w.get(k) for k in ("area","active","first","through","saved","actions","estimatedCodex","interventions","known")}
        v.update(revisit=w["area"] in seen)
        segments.append(v)
        if v["first"] is not None:seen.add(w["area"])
    waits=[dict(kind=w["category"],reason=w["reason"],seconds=w["estimate"],human=w["human"],tool=w["tool"],
            at=when(w["returned"]),action=c["action"]) for w,c in zip(r["waits"],r["calls"])]
    return dict(id=r["id"],session=sid,start=when(r["sent"]),end=when(received or r["sent"]+r["wall"]*1000),
        name=r["name"],hero=r["subclass"],status=status,original=r["result"],startAction=r["start"]["actions"],
        endReason=r["last"].get("reason"),endHp=r["last"].get("hp"),endMaxHp=r["last"].get("maxhp"),
        endAction=r["last"]["actions"],segments=segments,deaths=deaths,versions=versions,clock=clock,waits=waits,
        finalReceipt=bool(received),requests=sum(v["count"] for c in r["calls"] for v in c["requests"].values()),
        saving=sum(h["seconds"] for h in part if h["op"]=="save"),
        transition=sum(h["seconds"] for h in part if h["category"]=="transition"),
        faults=sum("error" in c for c in r["calls"]),
        interruptions=[dict(action=c["action"],message=c.get("error"),pending=c.get("pending"),status=c.get("status"))
                       for c in r["calls"] if c.get("error") or c.get("pending")])

def aggregate(routes):
    counts=Counter()
    estimated=Counter()
    for r in routes:
        for w in r["waits"]:
            counts[w["kind"]]+=1
            estimated[w["kind"]]+=w["seconds"]
    times={k:round(sum(r["clock"][k] for r in routes),6) for k in CLOCK}
    intervals=[dict(previous=a["id"],following=b["id"],seconds=round(wall(a["end"],b["start"]),3))
               for a,b in zip(routes,routes[1:])]
    span=wall(routes[0]["start"],routes[-1]["end"]) if routes else 0
    return dict(times=times,waits=sum(counts.values()),counts=dict(counts),estimated=dict(estimated),
        span=span,gaps=intervals,between=round(sum(i["seconds"] for i in intervals),3),
        fraction=times["estimatedCodex"]/max(.001,times["wall"]),deaths=sum(r["deaths"] for r in routes),
        localCalls=sum(r["requests"] for r in routes),faults=sum(r["faults"] for r in routes))

def visits(book,routes):
    """One observed entrance to the next. Reloading and restarting a route do not reset its clock."""
    rows=[]
    current=None
    seen=set(book.get("archivedLevels",()))
    for i,h in enumerate(book["history"],1):
        if not current or current["area"]!=h["area"]:
            # Existing saves and out-of-band changes have no entry timestamp.
            current=dict(area=h["area"],entered=None,startOrder=i,afterAction=None,startSession=h.get("session"))
            rows.append(current)
        q=current
        q.update(last=h["at"],endOrder=i)
        q["actions"]=q.get("actions",0)+h["actions"]
        if h["category"] in ("floor","revisit","optional"):
            q["active"]=round(q.get("active",0)+h["seconds"],6)
        if h.get("cleared") and not h.get("invalidated"):
            q.setdefault("clearAt",h["at"])
            q.setdefault("clearOrder",i)
            q.setdefault("known",h["end"].get("known"))
        if h["op"]=="save" and h["end"]["reason"]=="saved" and q.get("clearAt"):
            q["saveAt"]=h["at"]
        if h["area"]!=h["end"]["area"]:
            q.update(exitAt=h["at"],destination=h["end"]["area"])
            current=dict(area=h["end"]["area"],entered=h["at"],startOrder=i+1,
                         afterAction=h["end"].get("actions"),startSession=h.get("session"))
            rows.append(current)
    for q in rows:
        q["revisit"]=q["area"] in seen
        if q["area"] in book.get("archivedLevels",()):q["inherited"]=True
        seen.add(q["area"])
        if not q.get("entered") or not q.get("last"):continue
        begin,end=q["entered"],q["last"]
        for mark,key in (("clearAt","first"),("exitAt","through"),("saveAt","saved")):
            if q.get(mark):q[key]=round(wall(begin,q[mark]),4)
        # Real wall time includes between-route diagnostics; never attribute
        # an unobserved interval to model reasoning or silently remove it.
        covered=covered_clear=0
        clear=datetime.fromisoformat(q["clearAt"]) if q.get("clearAt") else None
        last=datetime.fromisoformat(begin)
        names=[]
        waits=[]
        for r in routes:
            left=max(last,datetime.fromisoformat(r["start"]))
            right=min(datetime.fromisoformat(end),datetime.fromisoformat(r["end"]))
            if right<=left:continue
            names.append(r["id"])
            covered+=(right-left).total_seconds()
            if clear and left<clear:covered_clear+=(min(right,clear)-left).total_seconds()
            last=right
            waits.extend(w for w in r["waits"] if left<=datetime.fromisoformat(w["at"])<right)
        q.update(routes=names,gap=round(max(0,wall(begin,end)-covered),4))
        if names:q.update(interventions=len(waits),estimatedCodex=round(sum(w["seconds"] for w in waits),4))
        if clear:q["gapToClear"]=round(max(0,q["first"]-covered_clear),4)
        if clear and covered_clear>0:
            before=[w for w in waits if wall(w["at"],q["clearAt"])>=0]
            q.update(beforeClear=len(before),waitToClear=round(sum(w["seconds"] for w in before),4))
    return [q for q in rows if q.get("last")]


def allocation(g):
    a=g.get("allocated") or {}
    items=[f"{k} +{v}" for group in ("stats","skills") for k,v in a.get(group,{}).items()]
    items+=["解锁 "+str(k) for k in a.get("trees",[])]
    return " · ".join(items)


def describe(kind,d,stats,factions=None):
    """Human-readable audit evidence. Never feed this projection into policies."""
    player=d.get("unit")=="player"
    outgoing=d.get("owner")=="player"
    name=d.get("name") or "未命名"
    skill=d.get("skill") or d.get("effect") or ""
    source=d.get("source") or "环境"
    if kind=="patrol":
        skip=d.get("choice")=="skip"
        stats["patrolSkip" if skip else "patrolFight"]+=1
        return "dialog",("跳过巡逻队" if skip else "迎战巡逻队"),(
            ("自动" if d.get("automatic") else "手动")+f' · {name} ({d.get("x")},{d.get("y")})')
    if kind=="sync-seed":
        return "rule","同步随机种子",f'{d["seed"]} · {d.get("verb","")}'
    if kind=="passage":
        label={"follow":"跟随掘洞者","cross":"穿越临时通道","land":"到达稳固地面","retreat":"折返","evacuate":"接敌后撤回稳固地面",
               "exit":"找到出口（未判清层）","review":"停在稳固地面等待决策"}.get(d.get("mode"),"通道观察")
        return "rule",label,f"已观察 {d.get('known',0)} 格 · 穿越 {d.get('crossings',0)} 次 · 等待 {d.get('waits',0)} 步"
    same=bool(factions and factions.get("player") and d.get("unit")!="player"
              and factions.get(d.get("unit"))==factions["player"])
    if kind=="death":
        if player:
            stats["deaths"]+=1
            return "death","角色死亡",d.get("cause") or (f"{source} · {skill}" if source!=name else "自身或环境伤害，参看状态和行动记录")
        if outgoing:
            boss=d.get("rank",0)>=4
            if same:
                stats["friendlyKills"]+=1
                return "friendly","误杀同阵营 · "+name,source+" · "+str(skill)
            stats["kills"]+=1
            direct=d.get("src")=="player"
            if boss:
                stats["bosses"]+=1
                stats["directBosses" if direct else "summonBosses"]+=1
            return "boss" if boss else "kill",("首领击杀 · " if boss else "击杀 · ")+name,("玩家" if direct else "召唤物")+" · "+source+(" · "+str(skill) if skill else "")
        if d.get("rank",0)>=4 and not same:
            ally=bool(factions and factions.get("player") and factions.get(d.get("owner"))==factions["player"])
            stats["alliedBosses" if ally else "otherBosses"]+=1
            return "otherBoss",("同阵营击杀 · " if ally else "其他首领死亡 · ")+name,source+(" · "+str(skill) if skill else "")
    if kind=="damage" and (player or outgoing):
        loss=d.get("loss",0)
        stats["loss" if player else "friendlyLoss" if same else "dealt"]+=loss
        text=f"{source} → {name}  {num(loss):g}  "+str(d.get("school") or "")
        parts=[skill,"原始 "+str(num(d.get("raw"))),"减免 "+str(num(d.get("mitigation"))),
               "吸收 "+str(num(d.get("shield"))),"溢出 "+str(num(d.get("overkill")))]
        if d.get("projectile"):parts.append("投射物")
        ref=d.get("launch") or d.get("decision")
        if ref:parts.append("决策 #"+str(ref))
        if d.get("x") is not None:parts.append(f'受击位置 ({d["x"]},{d.get("y")})')
        if d.get("crit"):parts.append("暴击")
        if d.get("reflected"):parts.append("反伤")
        if d.get("displacedBy"):parts.append("转移盾来源 "+str(d.get("displacer") or d["displacedBy"]))
        if d.get("displaced"):
            parts.append("伤害转移 "+str(num(d["displaced"]))+" → "+str(d.get("redirectTo")))
            if d.get("redirectSeq"):parts.append("承伤事件 #"+str(d["redirectSeq"]))
        return "hurt" if player else "friendly" if same else "deal",text," · ".join(filter(None,parts))
    if kind=="heal" and player and d.get("healed",0)>0:
        return "heal","恢复 "+str(num(d["healed"])),source
    if kind=="tactic":
        stats["decisions"]+=1
        if d.get("avoidedLine"):stats["avoidedLine"]+=1
        if d.get("skippedTargets"):stats["skippedTargets"]+=1
        parts=[skill,d.get("phase"),d.get("name")]
        if d.get("decision"):parts.append("决策 #"+str(d["decision"]))
        if d.get("avoidedLine"):parts.append("避开友军")
        if d.get("blockedTerrain"):parts.append("射线受地形阻挡")
        if d.get("skippedTargets"):parts.append("排除目标")
        if d.get("landing"):
            loc=d["landing"]
            if "requestedX" in loc:
                actual=(loc["x"],loc["y"])
                if "fromX" in loc and "fromY" in loc:
                    stats["movementAttempts"]+=1
                    if actual==(loc["fromX"],loc["fromY"]):
                        parts.append("未能移位")
                        stats["movementBlocked"]+=1
                    elif actual!=(loc["requestedX"],loc["requestedY"]):
                        parts.append("落点偏移")
                        stats["movementOffTarget"]+=1
                    else:parts.append("到达落点")
                parts.append(f'请求 ({loc["requestedX"]},{loc["requestedY"]}) · 实际落点 ({loc["x"]},{loc["y"]})')
            else:parts.append(f'计划落点 ({loc["x"]},{loc["y"]})')
        if d.get("aim"):parts.append(f'锥形瞄准 ({d["aim"]["x"]},{d["aim"]["y"]})')
        if "adjacentFoes" in d:parts.append(f'贴身敌人 {d["adjacentFoes"]}')
        if "adjacentAllies" in d:parts.append(f'贴身非敌对单位 {d["adjacentAllies"]}')
        sight=d.get("sight")
        if sight:
            parts.append(f'({sight["x"]},{sight["y"]}) → ({sight["tx"]},{sight["ty"]})')
            if sight["radius"]:parts.append(f'半径 {sight["radius"]}')
            parts.append("可见非敌对单位 "+("、".join(f'{a["name"]} ({a["x"]},{a["y"]})' for a in sight["allies"]) or "无"))
        return "rule",d.get("label") or skill," · ".join(str(x) for x in parts if x)
    if kind=="order":
        stats["orders"]+=1
        skill=skill or d.get("item") or d.get("verb")
        info=f'决策 #{d["decision"]} · {skill}'
        if d.get("landing") and d.get("ok"):
            loc=d["landing"]
            info+=f' · 请求 ({loc["requestedX"]},{loc["requestedY"]}) · 实际 ({loc["x"]},{loc["y"]})'
            if loc.get("message"):info+=" · "+loc["message"]
            label="到达落点" if loc["arrived"] else ("落点偏移" if loc["moved"] else "未能移位")
            stats["movementAttempts"]+=1
            if not loc["arrived"]:stats["movementOffTarget" if loc["moved"] else "movementBlocked"]+=1
            return "rule",label,info
        if d.get("targets") and isinstance(d["targets"],list):
            info+=" · "+" → ".join(f'({v.get("x")},{v.get("y")})' for v in d["targets"] if isinstance(v,dict))
        if d.get("ok") and (d.get("castReceipt") or {}).get("confirmed") is False:
            stats["unconfirmedCasts"]+=1
            return "stop","指令已受理，未确认施放",info
        return "rule" if d.get("ok") else "stop","指令已受理" if d.get("ok") else "指令失败",info
    if kind=="skill" and player:
        return "skill","使用 "+str(d.get("label") or skill),skill
    if kind in GEAR and player:
        item=d.get("item") or {}
        stats[kind]+=1
        parts=[d.get("slot"),item.get("quality")]+list(item.get("affixes") or [])
        if kind=="store":parts.append(f"地点 ({d.get('x')}, {d.get('y')})")
        if kind=="transfer" and d.get("loads"):
            w=d["loads"]
            parts.append(f"玩家负重 {w['from']} → {w['to']} · 队友负重 {w['recipientFrom']} → {w['recipientTo']}/{w['recipientMax']}")
            stats["weighedTransfers"]+=1
        if kind=="recycle" and "loadAfter" in d:
            if d.get("replacedBy"):parts.append("已穿上 "+d["replacedBy"])
            parts.append(f"负重 {d['loadBefore']} → {d['loadAfter']} · 金币 +{d['gold']:.2f}")
        label="从队友取回" if kind=="transfer" and d.get("loads",{}).get("receive") else GEAR[kind]
        return "loot" if kind=="pickup" else "gear",label+" · "+item.get("name","物品")," · ".join(str(k) for k in parts if k)
    if kind=="inscribe" and player:
        stats["inscriptions"]+=1
        title="铭文槽 "+str(d["slot"])+" · "+d.get("item",{}).get("name","")
        return "allocate",title,(d.get("previous") or "空位")+" → "+str(d.get("inscription",""))
    if kind=="level" and player:
        stats["levelups"]+=1
        return "level",f'升至 {d["level"]} 级',"原版结算"
    if kind in ("effect+","effect-") and player:
        return "status",("获得 " if kind=="effect+" else "解除 ")+str(d.get("effect","状态")),str(d.get("turns",""))+" 回合"
    if kind=="danger-settled":
        return "stop","低生命警报后的结算",f'触发时 {d["hp"]:.1f} / {d["maxhp"]:.1f} · 阈值 {d["threshold"]:.1f} · 恢复控制时 {d["readyHp"]:.1f} / {d["readyMax"]:.1f} · 经过 {d["readyTurn"]-d["turn"]} 个逻辑刻'
    if kind=="stop" and d["reason"] in RISKS:
        return "stop","中断 · "+d["reason"],f'{d.get("steps",0)} 次行动 · {num(d["ms"])} 毫秒'
    if kind=="zone":return "zone","场景切换",f'{d["zone"]} · {d["depth"]}'

def ledger(profile,folder,returns,run=None):
    if not re.fullmatch("[a-zA-Z0-9_-]{2,40}",profile):raise ValueError(profile)
    path=WORK/profile/"battle.sqlite3"
    book=with_origin(read(folder/"campaign"/"journey.json"),profile)
    routes=sorted([route(v,book,returns) for v in (folder/"campaign"/"voyages").glob("*.json")],key=lambda v:v["start"])
    totals=aggregate(routes)
    issues=[]
    if any(i["seconds"]<0 for i in totals["gaps"]):issues.append("计时段重叠，不能合并验收")
    frames={}
    stats=Counter()
    indices=defaultdict(dict)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=3)) as db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        sessions=[dict(s) for s in db.execute("""SELECT session,run,events,closed,fault FROM sessions
            WHERE (? IS NULL OR run=?) ORDER BY rowid""",(run,run))]
        keys={s["session"]:n for n,s in enumerate(sessions)}
        shots={(q["session"],q["seq"]):q for q in db.execute(SHOT_SELECT) if q["session"] in keys}
        factions={}
        for i,s in enumerate(sessions):
            if s["fault"]:issues.append(f'场次 {i+1} 写入异常')
            top=actions=0
            suffocation=False
            for row in db.execute("SELECT seq,tick,action,zone,depth,level,kind,data FROM events WHERE session=? ORDER BY seq",(s["session"],)):
                k=row["kind"]
                if row["seq"]!=top+1:issues.append(f'场次 {i+1} 事件 {top+1} 断号')
                top=row["seq"]
                a=row["action"]
                loc=area(row)
                indices[loc,a].setdefault((i,a),row["tick"])
                if k in ("profile","spawn"):
                    profile_data=json.loads(row["data"])
                    if profile_data.get("unit") and profile_data.get("faction"):
                        factions[profile_data["unit"]]=profile_data["faction"]
                    continue
                if k in ("profile","state","spawn","drop","start","projectile","melee"):continue
                if k=="shot":
                    shot=shots.get((s["session"],top))
                    if shot is None:continue
                d=json.loads(row["data"])
                if k in ("effect+","effect-") and d.get("unit")=="player" and d.get("effect")=="EFF_SUFFOCATING":
                    suffocation=k=="effect+"
                if k=="death" and d.get("unit")=="player" and d.get("src")=="player" and suffocation:
                    d.setdefault("cause","当时处于窒息状态 · 旧记录依据状态推断")
                if (i,a) not in frames:
                    frames[i,a]=[i,a,loc,row["level"],row["tick"],None,None,None,None,None,"起点",[],None]
                frame=frames[i,a]
                if k=="action":
                    actions+=1
                    if actions!=a:issues.append(f'场次 {i+1} 行动 {a} 不连续')
                    frame[2:11]=[loc,row["level"],row["tick"],d.get("x"),d.get("y"),num(d["hp"]),
                                num(d["maxhp"]),num(d.get("shield")),"引擎结算消耗能量" if d.get("verb")=="energy" else d.get("verb")]
                    frame[12]=d.get("air")
                    continue
                desc=describe_shot(shot,stats) if k=="shot" else describe(k,d,stats,factions)
                if desc:frame[11].append([top,row["tick"],*desc,loc if loc!=frame[2] else None])
            if s["closed"] and top!=s["events"]:issues.append(f'场次 {i+1} 已提交数不符')
            s.update(total=top,actions=actions)
            stats["events"]+=top
            stats["actions"]+=actions
    receipts=[]
    for index,h in enumerate(book["history"],1):
        end=h["end"]
        n=keys.get(h.get("session"))
        a=end["actions"]
        refs=[key for key,tick in indices[end["area"],a].items()
              if tick<=end["turn"] and (n is None or key[0]==n)]
        ref=refs[0] if len(refs)==1 else None
        details=[]
        # Early inventory actions used growth=True to mark a guarded command.
        projections=[]
        def fitting(record):
            risk=record.get("overload")
            if risk:
                w=risk["forecast"]
                load,cap=risk.get("actual",[w["load"],w["maxLoad"]])
                details.append(("interrupt","换装负重警报",f'{risk["name"]} · {load}/{cap} · 超重 {load-cap}'))
            for obj in record.get("worn") or []:
                if not isinstance(obj,dict) or not obj.get("forecast"):continue
                w=obj["forecast"]
                text=f'{obj["name"]} · 预计 {w["load"]}/{w["maxLoad"]}'
                if obj.get("position"):text+=f' · {obj["slot"]} 第 {obj["position"]} 槽'
                if obj.get("actual"):text+=" · 实测 "+"/".join(map(str,obj["actual"]))
                projections.append(dict(summary=text,changes=obj.get("changes",{}),deviations=obj.get("deviations",{})))
                changes=[f'{k} {a}→{b}' for k,(a,b) in obj.get("changes",{}).items()]
                if changes:text+=" · "+"，".join(changes)
                if obj.get("deviations"):text+=" · 偏差 "+str(obj["deviations"])
                details.append(("gear","试穿预测",text))
        growth=h.get("growth")
        fitting(h)
        if h["op"]=="refit":
            for gear in h.get("worn") or []:
                details.append(("gear","换装回执",str(gear.get("replaced") or "空位")+" → "+gear["name"]))
        for g in growth if isinstance(growth,list) else []:
            fitting(g)
            info=allocation(g)
            if info:details.append(("allocate","加点回执",info))
            for gear in g.get("worn",[]) or []:
                details.append(("gear","换装回执",str(gear.get("replaced") or "空位")+" → "+gear["name"]))
        if h["op"]=="level":details.append(("allocate","手动调整指令","退回 "+" ".join(h.get("unlearn",[]))+" · 申请 "+" ".join(h.get("talents",[]))))
        if h["op"] in ("water-breathing","restore-dry","upgrade","wear"):
            details.append(("gear","换装指令",str(h.get("expect") or h.get("worn"))))
        if h["op"]=="extract":details.append(("gear","提取结果",h.get("outcome") or "未确认"))
        if h["op"]=="transfer" and not h.get("error"):
            details.append(("gear","取回指令" if h.get("receive") else "转交指令",
                            h["expect"]+(" ← " if h.get("receive") else " → ")+h["recipient"]))
        if h["op"]=="break-ice" and not h.get("error"):
            details.append(("rule","攻击冰块",f'位置 ({h["x"]}, {h["y"]}) · 停止血线 {h["minLife"]:.0%}'))
        if h.get("trigger")=="dodge-contact":
            details.append(("rule","闪避后接战","确认移动一步且没有继续掉血，按当前职业规则处理单个普通敌人"))
        if h["op"]=="restore-capacity" and not h.get("error"):
            details.append(("gear","超重时解除疾病",f'{h["skill"]} · {h["loadBefore"]}/{h["capacityBefore"]} → {h["loadAfter"]}/{h["capacityAfter"]}'))
        if h.get("choice") and h["op"] in ("button","choose") and not h.get("error"):
            details.append(("dialog","对话选择"," · ".join(filter(None,[h.get("speaker"),h["choice"]]))))
            stats["dialogChoices"]+=1
        if h["op"]=="save" and end["reason"]=="saved":details.append(("save","存档确认",f'{round(h["seconds"],3)} 秒'))
        for kind,title,label in details:
            ok=ref in frames
            receipts.append(dict(at=h["at"],title=title,detail=label,area=end["area"],action=a,linked=ok))
            preview=projections.pop(0) if title=="试穿预测" else None
            if ok:
                event=[None,end["turn"],kind,title,label,end["area"]]
                if preview:event.append(preview)
                frames[ref][11].append(event)
            if kind=="allocate":stats["allocationReceipts"]+=1
    for v in routes:
        n=keys[v["session"]]
        for item in v["interruptions"]:
            f=frames.get((n,item["action"]))
            note=item["message"]
            if note:
                try:note=json.loads(note).get("error",note)
                except (ValueError,AttributeError):pass
                title="指令故障"
                stats["commandFaults"]+=1
            else:
                title="批次中断"
                note=str(item["status"])+" · 未执行 "+", ".join(str(o.get("verb") or o.get("op")) for o in item["pending"])
                stats["commandInterruptions"]+=1
            if f:f[11].append([None,None,"interrupt",title,v["id"]+" · "+str(note),None])
            else:issues.append(f'中断 {v["id"]} 无对应行动 {item["action"]}')
        for w in v["waits"]:
            f=frames.get((n,w["action"]))
            if f:f[11].append([None,None,"wait","等待 "+w["kind"],f'{w["reason"]} · 估算 {w["seconds"]:.3f} 秒',None])
            else:issues.append(f'计时 {v["id"]} 无对应行动 {w["action"]}')
    return dict(profile=profile,name=book["name"],hero=book["hero"],sessions=sessions,stats=stats,issues=issues,
        first=book["started"],last=book["updated"],span=wall(book["started"],book["updated"]),frames=list(frames.values()),
        receipts=receipts,totals=totals,routes=routes,visits=visits(book,routes),
        finished=len({h["area"] for h in book["history"] if h.get("cleared") and not h.get("invalidated")}))

def collect(folder,profile,run=None):
    returns=read(folder/"returns.json",{})
    data=[ledger(profile,folder,returns,run)]
    for root in sorted((folder/"characters").glob("*")):
        if root.name.startswith(("trial-","fixture-")) or not (root/"campaign"/"journey.json").is_file():continue
        if not (WORK/root.name/"battle.sqlite3").is_file():continue
        data.append(ledger(root.name,root,returns))
    return dict(generated=now().isoformat(timespec="seconds"),profiles=data)

def render(folder,profile,run=None):
    payload=collect(folder,profile,run)
    template=(HERE/"web/field.html").read_text("utf8")
    # Reuse the live panel's display names in the standalone file, offline.
    template=template.replace("__FITTING_SCRIPT__",(HERE/"web/fitting.js").read_text("utf8"))
    if run or not (folder/"REPORT.html").is_file():
        template=re.sub(r'(<nav id="mainNav">).*?(<select id="hero")',r'\1\2',template)
    text=json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    assert template.count("__FIELD_DATA__")==1
    atomic(folder/"FIELD.html",template.replace("__FIELD_DATA__",text.replace("<",r"\u003c")))
    for r in payload["profiles"]:
        r.pop("frames")
        if not run:print(r["name"],r["stats"]["actions"],r["stats"]["events"],r["totals"]["times"]["wall"],
              len(r["issues"]),sum(1 for a in r["receipts"] if not a["linked"]),flush=True)
    atomic(folder/"field-check.json",payload)
    return payload

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("profile")
    args=ap.parse_args()
    folder,_=locate(args.batch)
    render(folder,args.profile)
