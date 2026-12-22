"""Local, time-bounded QA and paired search. No cloud, live profile or source edits."""
import argparse
from collections import Counter
from datetime import timedelta
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import threading
import time
import traceback
from types import SimpleNamespace

from build_ai import WORK,ROOT
from checkpoints import atomic,exclusive,locate,now,read,watch
import tuning

CHECKS=("boss","ruins","hidden","Berserker3","Alchemist3","Archer3","commands","stream")
PORT=17653
FIELDS=("seconds","complete","reason","zone","depth","actions","known","kills","pickups","selfHits","floorCost","restActions",
        "hp","loadSeconds","transitionSeconds","profile","maximumPauseMs","medianMs","bill","exitBlocked")


def trial(case,variant,out):
    """Each trial imports the current code in a fresh interpreter."""
    import verify_ai as qa
    import verify_classes as classes
    qa.PORT=PORT
    qa.OUT=out
    if (WORK/f"{PORT}.key").exists():raise RuntimeError("QA port busy")
    if case in tuning.HEROES or case.endswith("3"):
        hero=case.removesuffix("3")
        settings=SimpleNamespace(levels=3 if case.endswith("3") else 1,seconds=10,baseline=False,develop=True)
        def apply(m):
            m.policy["battle"]=tuning.options(hero,variant)
        classes.sample(hero,classes.SAVES[hero],0,settings,apply)
        results=list(qa.REPORT.values())
    elif case in ("hidden","ruins","boss"):
        from verify_clear import sample
        results=[sample(case,0)]
    elif case=="commands":
        from verify_commands import run
        run("qa","Sprint")
        item=qa.REPORT["commands"]
        success=item["maximumPauseMs"]<100
        results=[dict(item,complete=success,reason="commands" if success else "pause-latency")]
    elif case=="stream":
        import verify_stream as stream
        qa.save_report("http",stream.http(stream.SAMPLE))
        qa.save_report("gapRejected",stream.gaps())
        qa.save_report("writer",stream.bench(stream.SAMPLE,3,[1,128,512],8))
        from verify_tactics import run
        run()
        results=[dict(complete=True,reason="stream",medianMs=qa.REPORT["writer"]["ms"])]
    else:raise ValueError(case)
    facts=[{k:v for k,v in r.items() if k in FIELDS or k=="deaths"} for r in results]
    for r in facts:
        if r.get("exitBlocked"):r["exitBlocked"]=r["exitBlocked"].get("reason","blocked")
    atomic(out/"done.json",dict(rows=facts))


def parse_lines(path):
    if not path.exists():return []
    return [json.loads(v) for v in path.read_text("utf8").splitlines() if v.strip()]


def append(path,item):
    with path.open("a",encoding="utf8") as f:
        f.write(json.dumps(item,ensure_ascii=False,separators=(",",":"))+"\n")
        f.flush()
        os.fsync(f.fileno())


def safety_report(folder,out,why):
    source=read(out/"timeout.json",{})
    cost=source.get("cost") or {}
    parts={k:round(cost.get(k,0),2) for k in ("policy","logic","vision","snapshot")}
    focus=max(parts,key=parts.get)
    suggestion={"policy":"检查重复寻路、地形阻挡、目标重选与技能条件。",
        "logic":"查看原版 NPC 行动、持续效果和同屏实体耗时。",
        "vision":"检查视野刷新次数，核对原版可见性和投射物覆盖。",
        "snapshot":"检查地图序列化、管道背压和数据库积压。"}[focus]
    if not any(parts.values()):suggestion="检查指挥请求日志、读档、弹窗及停止前最后一次可见状态。"
    text=(f"# 已停止后续游戏测试\n\n{now():%Y-%m-%d %H:%M:%S} 北京时间，{why}。\n\n"
          f"现场见 {out.relative_to(folder).as_posix()}，本轮记录的批次耗时为 {parts} 毫秒。{suggestion}\n"
          "本轮不会自行重试游戏，保留现场供排查。\n")
    atomic(folder/"HALT.md",text)


def run_one(folder,case,variant,index):
    stamp=now()
    out=folder/"runs"/f"{index:05d}-{case}-{variant}-{stamp:%H%M%S%f}"
    out.mkdir(parents=True)
    rev=tuning.version()
    detail=dict(at=stamp.isoformat(timespec="seconds"),case=case,variant=variant,revision=rev,
                path=out.relative_to(folder).as_posix())
    atomic(folder/"active.json",detail)
    with (out/"engine.log").open("ab") as log:
        cmd=[sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),folder.name,
             "--trial",case,variant,out.name]
        p=subprocess.Popen(cmd,cwd=ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        try:rc=p.wait(timeout=210)
        except subprocess.TimeoutExpired:
            safety_report(folder,out,"测试子进程未按时退出")
            raise RuntimeError("Trial still running, no subsequent trials")
    data=read(out/"done.json",{})
    rows=data.get("rows",[])
    limited=(out/"timeout.json").exists() or any(
        r.get("reason")=="time-limit" or r.get("seconds",0)>=10 for r in rows)
    if limited:
        safety_report(folder,out,"触发单层 10 秒上限")
    elif rc or not rows:
        safety_report(folder,out,"测试未正常返回，检查 engine.log 和数据库")
    detail.update(rows=rows,rc=rc,limited=limited,seconds=(now()-stamp).total_seconds(),
                  consistent=rev==tuning.version())
    append(folder/"history.jsonl",detail)
    return detail


def publish(folder,history,pairs,phase):
    revision=tuning.version()
    ranks={h:tuning.rank(pairs,revision,h) for h in tuning.HEROES}
    best={h:tuning.best_variant(stats) for h,stats in ranks.items()}
    atomic(folder/"ranking.json",dict(revision=revision,heroes=ranks,selected=best))
    floors=[r for d in history if d["case"]!="boss" for r in d["rows"] if "depth" in r]
    good=[r["seconds"] for r in floors if r["complete"]]
    stops=Counter(r.get("reason","unknown") for r in floors if not r["complete"])
    blocks=Counter(r["exitBlocked"] for r in floors if r.get("exitBlocked"))
    problems=sum(bool(d["rc"] or d["limited"]) for d in history)
    fastest=f"中位 {median(good):.3f} 秒，最慢 {max(good):.3f} 秒" if good else "暂无完成耗时"
    summary=f"累计 {len(history)} 批测试，{len(pairs)} 组配对，完成 {len(good)}/{len(floors)} 层，{fastest}，异常或超时批次 {problems}。"
    stamp=now()
    atomic(folder/"progress.json",dict(pid=os.getpid(),phase=phase,updated=stamp.isoformat(timespec="seconds"),
          summary=summary,stops=dict(stops),blocks=dict(blocks),selected=best,problems=problems))
    clock=read(folder/"clock.json",{})
    lines=["# ToME4 高速版夜间优化", "", f"更新于北京时间 {stamp:%Y-%m-%d %H:%M:%S}，状态 {phase}。", "",
           "本轮存档时间范围为 "+str(clock.get("start",""))+" 至 "+str(clock.get("end",""))+
           "。已保存的源码包和下次存档时间见 [clock.json](clock.json)。","",
           summary,"","按完整可达区清场计时。冷启动、切层、单独首领战另计。随机地图和中断单列。",
           "",f"未完成楼层按原因统计为 {dict(stops)}。切层中断为 {dict(blocks)}。","","## 同版同起点对照",
           "",f"版本 {revision}。至少 7 个完成配对、胜率不低于 75%、耗时中位降幅不低于 3%，再核对安全、探索和拾取。",
           "","|职业|候选|有效配对|快于默认|降幅中位数|候选失败|采用|","|---|---|---:|---:|---:|---:|---|"]
    for hero,ranking in ranks.items():
        for name,s in ranking.items():
            lines.append(f"|{hero}|{name}|{s['pairs']}|{s['wins']}|{s['gain']:.1%}|{s['failures']}|{'✓' if best[hero]==name else ''}|")
    eligible=[r for x in history if x["revision"]==revision for r in x["rows"] if r.get("floorCost") and r["complete"]]
    if eligible:
        columns=[("ms","批次总计"),("logic","游戏逻辑"),("policy","本地决策"),("vision","玩家视野刷新"),
                 ("snapshot","快照"),("npcAI","其中 NPC 决策"),("npcVision","其中 NPC 视野")]
        lines+=["","## 当前版本累计耗时","",f"已完成 {len(eligible)} 层。按所有清图批次累加，单位为秒。NPC 行动与视野计入游戏逻辑。","",
                "|"+"|".join(label for _,label in columns)+"|","|"+"---:|"*len(columns),
                "|"+"|".join(f"{sum(r['floorCost'].get(k,0) for r in eligible)/1000:.3f}" for k,_ in columns)+"|"]
    lines.extend(["","## 专项验收","","|场景|通过 / 已测|最近结果|","|---|---:|---|"])
    for case in CHECKS:
        tests=[d for d in history if d["case"]==case]
        if not tests:continue
        latest=tests[-1]
        passed=sum(not d["rc"] and not d["limited"] and len(d["rows"])==(3 if case.endswith("3") else 1)
                   and all(r["complete"] and not r.get("exitBlocked") for r in d["rows"]) for d in tests)
        lines.append(f"|{case}|{passed} / {len(tests)}|[报告]({latest['path']}/result.json)|")
    lines.extend(["","## 中断与待查",""])
    findings=[(d,r) for d in history for r in d["rows"] if not r["complete"] or r.get("exitBlocked")]
    if not findings:lines.append("暂无。")
    for d,r in findings[-18:]:
        reason=r.get("exitBlocked") or r.get("reason","unknown")
        lines.append(f"- {d['at'][11:19]} [{d['case']} / {d['variant']}]({d['path']}/result.json) {reason}，楼层 {r.get('depth','—')}。")
    lines.extend(["","## 最近测试",""])
    for d in reversed(history[-14:]):
        note="、".join(f"{r.get('reason','?')} {r.get('seconds','')}" for r in d["rows"]) or "检查日志"
        lines.append(f"- {d['at'][11:19]} [{d['case']} / {d['variant']}]({d['path']}/) {note}")
    atomic(folder/"REPORT.md","\n".join(lines)+"\n")
    return ranks


def run(folder,start,hours,max_jobs):
    end=start+timedelta(hours=hours)
    history=parse_lines(folder/"history.jsonl")
    pairs=parse_lines(folder/"pairs.jsonl")
    ranks=publish(folder,history,pairs,"运行中")
    backup=None
    check_count=sum(d["case"] in CHECKS for d in history)
    def ready():
        nonlocal backup
        while now()<end-timedelta(seconds=70) and len(history)<max_jobs:
            if any((folder/flag).exists() for flag in ("STOP","HALT.md","RELOAD")):return False
            if not backup and (not (folder/"clock.json").exists() or time.time()-(folder/"clock.json").stat().st_mtime>75):
                backup=threading.Thread(target=watch,args=(folder,start,hours),daemon=False)
                backup.start()
            if shutil.disk_usage(WORK).free<15*1024**3:
                atomic(folder/"HALT.md","磁盘可用空间低于 15 GiB，保留现有记录，停止新增测试。")
                return False
            if not list(WORK.glob("*.key")) and not (folder/"HOLD").exists():return True
            time.sleep(5)
        return False
    def execute(case,variant):
        nonlocal ranks
        result=run_one(folder,case,variant,len(history)+1)
        history.append(result)
        ranks=publish(folder,history,pairs,"运行中")
        print(result["path"],result["rc"],[r.get("reason") for r in result["rows"]],flush=True)
        return result

    while ready():
        # One coverage scenario after every full rotation of all classes.
        if check_count<=len(pairs)//len(tuning.HEROES):
            case=CHECKS[check_count%len(CHECKS)]
            variant=tuning.best_variant(ranks[case[:-1]]) if case.endswith("3") else tuning.BASE
            execute(case,variant)
            check_count+=1
        else:
            hero=tuning.HEROES[len(pairs)%len(tuning.HEROES)]
            variant=tuning.choose(hero,ranks[hero])
            order=[tuning.BASE,variant]
            if len(pairs)//len(tuning.HEROES)%2:order.reverse()
            first=execute(hero,order[0])
            if first["rc"] or first["limited"] or not ready():break
            second=execute(hero,order[1])
            if second["rc"] or second["limited"]:break
            if first["consistent"] and second["consistent"] and first["revision"]==second["revision"]:
                a,b=(first,second) if order[0]==tuning.BASE else (second,first)
                pair=dict(hero=hero,variant=variant,revision=first["revision"],
                          stock=a["rows"][0],trial=b["rows"][0],source=[a["path"],b["path"]])
                append(folder/"pairs.jsonl",pair)
                pairs.append(pair)
                ranks=publish(folder,history,pairs,"运行中")
        # Keep only one engine active. Space pairs across the requested window
        # so launch overhead and accumulated fixture data stay bounded.
        if not ready():break
        target=start+timedelta(seconds=hours*3600*len(history)/max_jobs)
        while now()<target and ready():time.sleep(min(5,max(0,(target-now()).total_seconds())))
    phase="诊断暂停" if (folder/"HALT.md").exists() else "手动停止" if (folder/"STOP").exists() else "更新待重启" if (folder/"RELOAD").exists() else "本轮完成"
    publish(folder,history,pairs,phase)
    atomic(folder/"active.json",{"phase":phase,"at":now().isoformat()})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("--hours",type=int,default=10,choices=range(1,25))
    ap.add_argument("--max-jobs",type=int,default=720)
    ap.add_argument("--trial",nargs=3,metavar=("CASE","VARIANT","DIR"))
    args=ap.parse_args()
    folder,start=locate(args.batch)
    if args.trial:
        case,variant,tag=args.trial
        out=(folder/"runs"/tag).resolve()
        assert out.parent==(folder/"runs").resolve() and out.is_dir()
        trial(case,variant,out)
    else:
        if not 1<=args.max_jobs<=1800:ap.error("1-1800 jobs")
        if not folder.is_dir() or now()<start:ap.error("Create the batch directory first at or after start")
        with exclusive(folder/"worker.lock"):
            try:run(folder,start,args.hours,args.max_jobs)
            except Exception:
                atomic(folder/"HALT.md","# 运行异常，已停止后续测试\n\n"+traceback.format_exc())
                raise


if __name__=="__main__":main()
