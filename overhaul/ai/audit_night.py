"""Reconcile completed fixture journals with game events. Never query a live character."""
import argparse
from collections import Counter,defaultdict,deque
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import time
from statistics import median
from checkpoints import atomic,exclusive,locate,now,read
from build_ai import WORK

HERO={"Archer":"弓箭手","Alchemist":"炼金术士","Berserker":"狂战士","commands":"指令与暂停"}
FMT="v2"


def journal(db,entry):
    issues=[]
    if db.execute("pragma quick_check").fetchall()!=[("ok",)]:issues.append("SQLite quick_check")
    sessions=db.execute("select session,closed,events,fault from sessions").fetchall()
    if len(sessions)!=1:issues.append(f"会话数 {len(sessions)}")
    for session,closed,expected,fault in sessions:
        count,distinct,lo,hi=db.execute("select count(*),count(distinct seq),min(seq),max(seq) from events where session=?",(session,)).fetchone()
        if not closed or fault:issues.append("写入未正常关闭")
        if not (lo==1 and count==distinct==hi==expected):
            issues.append(f"事件序号 {lo}～{hi}，去重 {distinct}，实收 {count}，应收 {expected}")
    events=db.execute("select count(*) from events").fetchone()[0]
    if events!=sum(r[2] for r in sessions):issues.append("会话事件数不符")
    actions,unique,lo,hi=db.execute("select count(*),count(distinct action),min(action),max(action) from events where kind='action'").fetchone()
    if actions and not (lo==1 and unique==actions==hi):issues.append("行动序号不连续")
    timed=sum(r.get("actions",0) for r in entry["rows"])
    if timed>actions:issues.append(f"计时内行动 {timed} 超出全程 {actions}")
    n=Counter(events=events,actions=actions)
    n["rest"]=db.execute("select count(*) from events where kind='action' and data->>'$.verb'='rest'").fetchone()[0]
    tactics=Counter()
    damage=Counter()
    timeline=deque(maxlen=12)
    interrupted=any(not r["complete"] or r.get("exitBlocked") for r in entry["rows"])
    for kind,ac,data in db.execute("select kind,action,data from events where kind in ('damage','death','heal','tactic') order by id"):
        d=json.loads(data)
        if kind=="tactic":
            n["tactics"]+=1
            k=d.get("skill") or "?"
            tactics[k]+=1
            if d.get("preferred"):n["prefer"]+=1
            if d.get("frontier"):n["frontier"]+=1
            if interrupted:timeline.append([ac,"行动",k,d.get("name",""),d.get("label","")])
        elif kind=="damage":
            loss=d.get("loss") or 0
            if d.get("unit")=="player":
                n["taken"]+=loss
                if d.get("owner")=="player" and loss>0:n["selfHits"]+=1
                damage[d.get("skill") or d.get("effect") or d.get("source") or "?"]+=loss
                if interrupted:timeline.append([ac,"受伤",d.get("skill") or d.get("effect") or "",d.get("source",""),round(loss,2)])
            elif d.get("owner")=="player":n["dealt"]+=loss
        elif d.get("unit")=="player":
            if kind=="death":n["deaths"]+=1
            if kind=="heal":n["healed"]+=d.get("healed",0)
    return n,issues,list(timeline),damage,tactics


def check_fixture(folder,entry):
    profiles={r["profile"] for r in entry["rows"] if r.get("profile")}
    if len(profiles)!=1:raise ValueError("独立档案数量错误")
    profile=profiles.pop()
    if not re.fullmatch(r"fixture-[A-Za-z0-9_-]+",profile):raise ValueError("只读测试档案")
    base=(WORK/profile).resolve()
    path=(base/"battle.sqlite3").resolve()
    result=(folder/entry["path"]/"result.json").resolve()
    if (base.parent!=WORK.resolve() or path.parent!=base or not (base/".disposable").is_file()
            or not result.is_relative_to((folder/"runs").resolve())):raise ValueError("测试路径不符")
    files=[path,path.with_name("battle.sqlite3-wal"),result]
    def stamp():return [FMT]+[[p.stat().st_size,p.stat().st_mtime_ns] if p.exists() else None for p in files]
    return profile,path,result,stamp


def scan(folder,entry,old):
    hero=entry["case"].removesuffix("3")
    if hero not in HERO:hero="Archer"
    row=dict(hero=hero,case=entry["case"],path=entry["path"],revision=entry["revision"],variant=entry["variant"])
    try:
        profile,path,result,stamp=check_fixture(folder,entry)
        if old and old.get("stamp")==stamp() and old.get("profile")==profile and not old.get("issues"):
            return old
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
            n,issues,timeline,damage,tactics=journal(db,entry)
        for r in read(result).values():
            if not isinstance(r,dict):continue
            for receipt in r.get("growth") or []:
                n["receipts"]+=1
                p=receipt.get("allocated") or {}
                n["stat"]+=sum(p.get("stats",{}).values())
                n["skill"]+=sum(p.get("skills",{}).values())
                n["tree"]+=len(p.get("trees",[]))
                n["worn"]+=len(receipt.get("worn",[]))
                n["growthActions"]+=receipt.get("spentActions",0)
        if n["growthActions"]>n["actions"]:issues.append("养成行动总数异常")
        if hero==entry["case"] and hero!="commands" and entry["variant"]=="stock":
            original=entry["rows"][0]
            row["first"]={k:original.get(k) for k in ("seconds","complete","known","kills","hp","pickups")}
            if original.get("restActions",n["rest"])!=n["rest"]:issues.append("报告与数据库休息次数不符")
        row.update(profile=profile,stamp=stamp(),issues=issues,counts=dict(n),timeline=timeline,
                   damage=dict(damage),skills=dict(tactics))
    except (OSError,ValueError,TypeError,sqlite3.DatabaseError,KeyError) as exc:
        row.update(issues=[str(exc)],counts={})
    return row


def summary(rows):
    totals=defaultdict(Counter)
    hits=defaultdict(Counter)
    skills=defaultdict(Counter)
    for row in rows.values():
        if row["issues"]:continue
        h=row["hero"]
        totals[h].update(row["counts"])
        totals[h]["profiles"]+=1
        hits[h].update(row["damage"])
        skills[h].update(row["skills"])
    return {k:dict(v,incoming=hits[k].most_common(5),frequent=skills[k].most_common(5)) for k,v in totals.items()}


def safe(s):
    return str(s).replace("|","/").replace("\n"," ").replace("<","&lt;")


def markdown(result):
    lines=["# 关闭后的测试存档核对", "",
           f"北京时间 {result['checked'][:19].replace('T',' ')}。已检查 {len(result['rows'])} 个独立副本，异常 {result['errors']} 个。纯回放批次无新游戏档案。", "",
           "检查 SQLite 快速一致性、正常关闭、事件序号唯一连续、声明与实际行数、行动序号、计时行动上限。汇总只含核对通过的完整会话，包含进出层及中断前行动。指令压力测试单列。", "",
           "| 职业 | 副本 | 事件 | 行动 | 本地战术 | 优先选敌 | 角色死亡 | 自伤次数 | 承伤 | 造成生命损失 | 治疗 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def table(fields):
        for h,t in result["totals"].items():
            lines.append("| "+HERO[h]+" | "+" | ".join(f"{t.get(f,0):,.0f}" for f in fields.split())+" |")
    table("profiles events actions tactics prefer deaths selfHits taken dealt healed")
    lines+=["","## 固定首层的默认方案","",
            "按起始存档和代码版本分组，只含核对通过的默认方案。各项均列完成样本中位数，行动列为完整单层会话。跨版本有先后顺序与战斗随机性，不能当作交替配对试验。","",
            "| 职业 | 版本 | 完成 / 样本 | 秒 | 行动 | 休息 | 已知格 | 击杀 | 拾取 | 结束生命 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    groups=defaultdict(list)
    for r in result["rows"].values():
        if "first" in r and not r["issues"]:groups[(r["hero"],r["revision"])].append(r)
    for (hero,rev),sample in sorted(groups.items(),key=lambda x:x[0][0]):
        complete=[r for r in sample if r["first"]["complete"]]
        values=[[r["first"]["seconds"],r["counts"]["actions"],r["counts"]["rest"],r["first"]["known"][1],
                 r["first"]["kills"],r["first"]["pickups"],r["first"]["hp"]] for r in complete]
        cells=[f"{median(v):.3f}" if not i else f"{median(v):.1f}" for i,v in enumerate(zip(*values))]
        lines.append(f"| {HERO[hero]} | {rev[:8]} | {len(complete)} / {len(sample)} | "+" | ".join(cells or ["—"]*7)+" |")
    lines+=["","## 养成回执","","| 职业 | 本地回执 | 属性点 | 技能点 | 解锁技能树 | 装备穿戴 | 消耗行动 |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    table("receipts stat skill tree worn growthActions")
    lines+=["","仅按结果中保留的本地养成回执统计。重复检查可能合并，回执数不能用于推算模型调用。伤害按实际生命损失计，含归属角色的召唤物。", "",
            "## 战术与承伤来源",""]
    for h,t in result["totals"].items():
        if h=="commands":continue
        lines+=["### "+HERO[h],""]
        for k,title in (("frequent","常用动作及次数"),("incoming","主要承伤来源及生命损失")):
            lines+=[title+"　"+"，".join(f"{safe(a)} {b:,.0f}" for a,b in t[k]),""]
    lines+=["## 须复核的记录与中断现场",""]
    for index,r in result["rows"].items():
        if not r["issues"] and not r.get("timeline"):continue
        lines+=[f"### [第 {index} 批 · {HERO[r['hero']]}]({r['path']}/result.json)",""]
        if r["issues"]:lines+=[safe("。".join(r["issues"])),""]
        if r.get("timeline"):
            lines+=["| 行动号 | 类型 | 动作或效果 | 单位 | 规则或损失 |","|---:|---|---|---|---|"]
            lines+=["| "+" | ".join(map(safe,x))+" |" for x in r["timeline"]]
            lines.append("")
    lines+=["[逐批核对明细](audit.json)　[回到总览](REPORT.html)",""]
    return "\n".join(lines)


def audit(folder,full=False):
    with exclusive(folder/"audit.lock"):
        cache={} if full else read(folder/"audit.json",{}).get("rows",{})
        rows={}
        for i,line in enumerate((folder/"history.jsonl").read_bytes().splitlines(keepends=True),1):
            if not line.endswith(b"\n"):continue
            entry=json.loads(line)
            if entry["case"]=="stream":continue
            key=str(i)
            rows[key]=scan(folder,entry,cache.get(key))
        issues={k:r["issues"] for k,r in rows.items() if r["issues"]}
        result=dict(checked=now().isoformat(timespec="seconds"),errors=len(issues),rows=rows,totals=summary(rows))
        atomic(folder/"audit.json",result)
        atomic(folder/"AUDIT.md",markdown(result))
        print("Audited",len(rows),"fixtures,",sum(v["events"] for v in result["totals"].values()),"verified events,",len(issues),"issues")
        for i,msg in list(issues.items())[:4]:print(i,msg)
        return not issues


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--full",action="store_true")
    args=parser.parse_args()
    start=time.perf_counter()
    success=audit(locate(args.batch)[0],args.full)
    print(f"{time.perf_counter()-start:.2f}s")
    raise SystemExit(0 if success else 1)
