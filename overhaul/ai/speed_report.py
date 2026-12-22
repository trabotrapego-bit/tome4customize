"""Generate a reproducible speed report from completed real-engine tests."""
from pathlib import Path
from statistics import median
import argparse
import json
from build_ai import WORK
from ai import valid_name

MODES=("interactive","bare","full")
TITLES={"explore":"自动探索","dense":"密集战斗","boss":"首领战","wait":"安全区等待","movement":"已知路线移动"}
TRIALS=("explore","dense","boss","transition")


def recent(required,explicit=None):
    tests=WORK/"tests"
    dirs=[tests/valid_name(explicit)] if explicit else sorted(tests.iterdir(),reverse=True)
    for folder in dirs:
        path=folder/"result.json"
        if not path.is_file():continue
        try:r=json.loads(path.read_text("utf8"))
        except json.JSONDecodeError:continue
        if set(required)<=r.keys():return folder.name,r
    raise ValueError("No complete test for "+str(required))


def summarize(args):
    scene_id,scenes=recent((*TRIALS,"trials"),args.scenes)
    bench_id,bench=recent(("wait","sustained","integrity"),args.bench)
    movement_id,move=recent(("movement",),args.movement)
    fov_id,fov=recent(("fov",),args.fov)
    groups={k:scenes[k] for k in TRIALS[:-1]}
    groups["movement"]=move["movement"]["median"]
    groups["wait"]=bench["wait"]["median"]
    data=scenes["trials"]
    for case in TRIALS:
        for mode in MODES:
            rows=[t for t in data if t["mode"]==mode and t["case"]==case]
            if len(rows)<3:raise ValueError("At least three samples per mode required")
            if case!="transition" and not all(t["actions"]>0 for t in rows):raise ValueError("Empty sample")
    def pooled(mode):
        samples=[t for t in data if t["mode"]==mode and t["case"]!="transition"]
        return sum(t["actions"] for t in samples)/sum(t["seconds"] for t in samples)
    combined={m:pooled(m) for m in MODES}
    pause=bench["wait"]["pause_ms"]
    soak=bench["sustained"]
    checks=fov["fov"]["cost"]["detail"]["checks"]
    metrics={"combined":combined,"groups":groups,"pause_max_ms":max(pause),
             "recording_ratio":combined["full"]/combined["bare"],
             "speedup":combined["full"]/combined["interactive"],
             "transition":scenes["transition"],"soak":soak,"fov_checks":checks}
    conditions={"full_above_90_percent":metrics["recording_ratio"]>=.9,
                "batch_above_twice":metrics["speedup"]>=2,
                "pause_below_100ms":max(pause)<100,
                "continuous_events":bool(bench["integrity"]["continuous_sequences"] and
                     bench["integrity"]["actions_verified"]==soak["actions"] and
                     not soak["errors"] and not soak["end_backlog"]),
                "verified_fov":checks>0}
    metrics["conditions"]=conditions
    metrics["sources"]={"scenes":scene_id,"bench":bench_id,"movement":movement_id,"fov":fov_id}
    lines=["# ToME 4 高速版实测记录","",
           "测试用本机 Windows x64 独立引擎和隔离存档。每次加载后通过命名管道发送指令。计时从发出指令开始，到收到下一次就绪或弹窗状态结束。排除程序启动、读入测试档和人工思考。","",
           "## 吞吐与响应","",
           "单位为消耗正能量的玩家行动数每秒。各场景取中位数，综合行将探索、密集战斗、首领战的全部行动数除以各模式总用时。保留率以高速关闭采集为基准，倍数以逐动作交互为基准。","",
           "| 场景 | 逐动作交互 | 高速无采集 | 高速完整采集 | 保留率 | 倍数 |",
           "|---|---:|---:|---:|---:|---:|"]
    for key,s in list(groups.items())+[("combined",combined)]:
        i,b,f=(s[m] for m in MODES)
        lines.append(f'| {TITLES.get(key,"三场景综合")} | {i:.1f} | {b:.1f} | {f:.1f} | {100*f/b:.1f}% | {f/i:.2f}× |')
    transition=scenes["transition"]
    lines.extend(["","三种模式的切图耗时中位数依次为 "+ "、".join(f'{transition[m]:.3f} 秒' for m in MODES)+"。切图本身不消耗玩家行动，单独计时。","",
        f'在连续等待时测量 {len(pause)} 次暂停。从客户端发出暂停到就绪的中位数为 {median(pause):.2f} 毫秒，最大值为 {max(pause):.2f} 毫秒。长时间地图生成、存盘和外部系统阻塞不在这项测试中。',"",
        "## 持续采集","",
        f'在安全地点以完整采集连续执行 {soak["actions"]:,} 次等待，用时 {soak["seconds"]:.2f} 秒，共推进 {soak["ticks"]:,} 个逻辑步，平均 {soak["aps"]:,.1f} 次行动每秒。模拟浏览器每隔 250 毫秒拉取状态，每秒读取汇总。状态读取中位耗时 {soak["state_ms"]:.2f} 毫秒，汇总最长 {soak["max_summary_ms"]:.2f} 毫秒。采样时最多有 {soak["max_backlog"]} 条待写入，结束时为 {soak["end_backlog"]} 条，最后一次采样的游戏常驻内存为 {soak["resident_mb"]:.0f} MB。',
        "",f'完整性检查核对了 {bench["integrity"]["actions_verified"]:,} 次独立行动、会话连续序号与 SQLite 文件。另一次测试逐次核对原版和原生视野扫描，两者占用格的顺序和数量通过 {checks:,} 次检查。',"",
        "## 口径与限制","",
        "逐动作模式开启正常绘制，控制端对每一步单独发命令并等待就绪。高速模式使用本地批处理。三种模式都使用原版能量与结算逻辑。采集开关控制事件记录，基本控制状态始终可用。普通场景运行监控服务，持续采集测试另加网页请求。","",
        "探索从同一楼层存档出发。密集战斗从四名骷髅战士出现处出发。首领战为比尔与狼。切图从世界地图进入科普尔废墟。每轮加载同一份存档，沿用游戏随机数。战斗遇到危险、弹窗、敌人清空或预算用尽即结束。短战斗容易受随机结算、首次载入技能、窗口调度与其他进程影响。综合结果偏重探索。每轮的行动数和耗时见下表。","",
        "| 场景 | 模式 | 轮次 | 行动数 | 毫秒 | 结束原因 |","|---|---|---:|---:|---:|---|"])
    for t in data:
        lines.append(f'| {TITLES.get(t["case"],"切图")} | {t["mode"]} | {t["rep"]+1} | {t["actions"]} | {t["seconds"]*1000:.1f} | {t["reason"]} |')
    lines+=["","原始报告在工作区的以下目录。",""]+[f'- `.win/ai/tests/{i}/result.json`' for i in metrics["sources"].values()]
    folder=WORK/"tests"/scene_id
    (folder/"speed.json").write_text(json.dumps(metrics,indent=2),encoding="utf8")
    (folder/"speed.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(folder/"speed.md")
    print(json.dumps(metrics,ensure_ascii=False,indent=2))
    if args.strict and not all(conditions.values()):raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ["scenes","bench","movement","fov"]:parser.add_argument("--"+k)
    parser.add_argument("--strict",action="store_true")
    summarize(parser.parse_args())

