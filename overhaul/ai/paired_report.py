"""Offline quality audit for controlled paired saves. Reads committed events, never drives the AI."""
from collections import Counter,defaultdict
from contextlib import closing
from statistics import median
from pathlib import Path
import argparse
import sqlite3
import json
from checkpoints import ROOT,locate,now,read,atomic

def row(root):
    r=read(root/"run.json")
    h=read(root/"campaign"/"journey.json")
    key=root.name
    area,depth=r["start"]["area"].rsplit(":",1)
    case=dict(case=key,mode=r["mode"],source=r["source"]["signature"],state=r["startingDigest"],
              version=r["version"],hero=r["start"]["hero"]["subclass"],session=r["session"],start=r["created"],
              area=r["start"]["area"],result=r["result"],steps=r["commandCount"],interventions=len(r["waits"]),
              tool=r["tool"],estimate=r["estimatedCodex"],human=r["human"],game=r["engineBatch"],
              active=r["stageSeconds"],wall=r["wall"],other=r["localOther"],checkpoints=r["marks"],
              reasons=dict(Counter(w["reason"] for w in r["waits"])),
              categories={k:dict(n=sum(1 for w in r["waits"] if w["category"]==k),
                          seconds=sum(w["estimatedCodex"] for w in r["waits"] if w["category"]==k))
                        for k in ("routine","boss","fault","risk","unknown")})
    before=r.get("beforeExit",{})
    case.update(known=before.get("known"),opened=before.get("opened"),missed=before.get("missed"),sealed=before.get("other"))
    path=(ROOT/".win"/"ai"/key/"battle.sqlite3").resolve()
    if path.parent.parent!=(ROOT/".win"/"ai").resolve():raise ValueError(key)

    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as d:
        q=d.execute
        raw=list(q("select session,events,closed,fault from sessions"))
        check=q("pragma quick_check").fetchone()[0]
        counts=q("select count(*),min(seq),max(seq),sum(kind='action'),max(action) from events").fetchone()
        count,lo,hi,actions,last=counts
        case["integrity"]=bool(check=="ok" and len(raw)==1 and raw[0][0]==r["session"] and not raw[0][3]
                and raw[0][1]==count and raw[0][2] and lo==1 and hi==count and last==actions)
        kinds=dict(q("select kind,count(*) from events where zone=? and depth=? group by kind",(area,int(depth))))
        case.update(events=count,actions=actions,pickups=kinds.get("pickup",0),wear=kinds.get("wear",0),kept=kinds.get("keep",0),
            deaths=q("select count(*) from events where kind='death' and data->>'$.unit'='player'").fetchone()[0],
            nadir=q("select min(data->>'$.after') from events where kind='damage' and data->>'$.unit'='player'").fetchone()[0],
            stops=dict(q("select data->>'$.reason',count(*) from events where kind='stop' group by 1")))
    return case

def analyze(folder):
    rows=[row(p.parent) for p in sorted((folder/"paired").glob("trial-*/run.json"))]
    groups=defaultdict(list)
    for r in rows:groups[r["version"],r["source"],r["state"]].append(r)
    result=[]
    for (version,src,state),data in groups.items():
        pairs=defaultdict(dict)
        for r in data:
            prefix,j=r["case"].rsplit("-",1)
            k=(prefix,j[1:])
            if r["mode"] in pairs[k]:raise ValueError(k)
            pairs[k][r["mode"]]=r
        valid=[];checks=[]
        for (prefix,n),pair in pairs.items():
            names=["directed","local"]
            if any(mode not in pair for mode in names):continue
            a,b=(pair[m] for m in names)
            allowed=all(r["integrity"] and r["result"]=="complete" and "saved" in r["checkpoints"] for r in (a,b))
            ok=allowed and not b["deaths"] and b["known"]>=a["known"] and b["opened"]>=a["opened"] and not b["missed"]
            checks.append(dict(number=n,profiles=[r["case"] for r in (a,b)],complete=allowed,quality=ok,
                              pickupChange=b["pickups"]-a["pickups"],keptChange=b["kept"]-a["kept"]))
            if allowed:valid.extend([a,b])
        item=dict(version=version,signature=src,initial=state,profiles=len(data),area=data[0]["area"],checks=checks)
        for mode in ("directed","local"):
            cases=[r for r in valid if r["mode"]==mode]
            if not cases:continue
            agg=dict(n=len(cases),zero=sum(r["interventions"]==0 for r in cases),
                     medianFirst=median(r["checkpoints"]["first"]["wall"] for r in cases),
                     medianEnter=median(r["checkpoints"]["entered"]["wall"] for r in cases),
                     medianSave=median(r["wall"] for r in cases))
            for k in ("wall","estimate","tool","game","human","other","interventions","deaths","pickups","opened",
                      "wear","steps","events","kept","actions"):
                agg[k]=sum(r[k] for r in cases)
            agg["waitShare"]=agg["estimate"]/agg["wall"]
            item[mode]=agg
        result.append(item)
    return dict(at=now().isoformat(timespec="seconds"),groups=result,rows=rows)

def write(folder):
    report=analyze(folder)
    atomic(folder/"paired"/"summary.json",report)
    notes=["# 同一入口存档的端到端对照","",f'最后核对时间为北京时间 {report["at"][:19].replace("T"," ")}。',"",
      "开始时角色已从相同入口存档加载，尚未执行行动。计时从发送第一条指令到各自的目标，包含启动控制程序、换层、处理异常和等待。冷启动游戏、复制存档和准备入口独立计量，不计入清层。",
      "首次清完是引擎确认完成可达区域探索且没有可见敌人。之后打开可见宝箱、重新清场、依原版规则评估并穿戴装备，进入下一层。最后在安全位置等待存档完成确认。三列均从同一起点累计，不能相加。",
      "对照组在清层批次需要判断时由 Codex 下令，本地组优先执行预设规则。同一组的游戏和控制代码、起点存档、角色公开状态摘要必须一致。原版随机结算和下层生成仍会变化。保留所有记录，结果仅汇总两侧均成功且事件序号通过核对的配对。","",
      "初次真实迷宫一层从进图到首次清完约 121 秒，到下一层约 235 秒。原存档已推进，且其间有开发工作，这两个值只作历史参照。",""]
    for g in report["groups"]:
        notes.extend([f'## {g["area"]} · 版本 {g["version"][:10]}',"",
          f'存档指纹为 {g["signature"][:16]}，角色起点摘要为 {g["initial"][:16]}，共 {g["profiles"]} 次记录。',"",
          "|模式|完整配对数|首次清完中位秒|到下层中位秒|存档中位秒|实耗合计秒|介入次数|介入估算秒|等待占比|零介入|",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for mode,name in (("directed","指令"),("local","本地")):
            if mode not in g:continue
            a=g[mode]
            notes.append(f'|{name}|{a["n"]}|{a["medianFirst"]:.3f}|{a["medianEnter"]:.3f}|{a["medianSave"]:.3f}|{a["wall"]:.3f}|{a["interventions"]}|{a["estimate"]:.3f}|{a["waitShare"]:.1%}|{a["zero"]}|')
        notes.extend(["","|记录|首次清完|到下层|存档|游戏批次|工具|介入估算|人工|其他本地|行动|已知格|拾取|开箱|保留|死亡|最低受击后生命|",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for r in sorted(report["rows"],key=lambda x:x["start"]):
            if (r["version"],r["source"],r["state"])!=(g["version"],g["signature"],g["initial"]):continue
            def tm(mark):
                v=r["checkpoints"].get(mark)
                return f'{v["wall"]:.3f}' if v else "未完成"
            notes.append(f'|[{r["case"]}]({r["case"]}/run.json)|{tm("first")}|{tm("entered")}|{tm("saved")}|{r["game"]:.3f}|{r["tool"]:.3f}|{r["estimate"]:.3f}|{r["human"]:.3f}|{r["other"]:.3f}|{r["actions"]}|{r["known"]}|{r["pickups"]}|{r["opened"]}|{r["kept"]}|{r["deaths"]}|{round(r["nadir"],1) if r["nadir"]!=None else "—"}|')
        notes.append("")
        for c in g["checks"]:
            notes.append(f'- 第 {c["number"]} 对{"已核对" if c["complete"] else "待核对"}。探索、开箱与生存检查{"通过" if c["quality"] else "需复核"}。拾取事件差 {c["pickupChange"]:+d}，转化箱保留件数差 {c["keptChange"]:+d}。')
        notes.append("")
        print(g["version"][:10],[(mode,v["n"],round(v["medianFirst"],3),round(v["medianEnter"],3),round(v["medianSave"],3),
             round(v["estimate"],3),round(v["wall"],3),f'{v["waitShare"]:.2%}',v["pickups"],v["deaths"]) for mode in ("directed","local") if (v:=g.get(mode))])
    notes.extend(["## 时间归因与限制","",
      "游戏批次只统计引擎内部 run 计时。工具时间取请求发出到本地控制程序进入，以及需要继续时程序结束到工具返回之间的时间。人工等待只计明确标注的等待，本轮没有人工确认。其他本地时间包括单次操作、进程间通信、整备、文件写入和存档等，不等同于纯计算时间。",
      "介入次数不含启动任务的第一次指令。估算介入时间是上次工具返回到下一次 Codex 发出处理指令之间的时间，扣除可识别的人工等待，包含调度和生成，无法单独测量纯思考。原始请求、按原因的分类和时间戳见相应 run.json。","",
      "拾取次数按数据库事件计数。不同随机掉落可能改变件数和保留数，不能据此断言所有物品价值相同。已知格数是原版已探索或可见格数，不包含无法到达的未知格。密库按两侧同一策略记录待访。完整试验汇总见 [summary.json](summary.json)。"])
    atomic(folder/"paired"/"RESULTS.md","\n".join(notes)+"\n")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    folder,_=locate(ap.parse_args().batch)
    write(folder)
