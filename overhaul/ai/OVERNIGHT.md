# 本地持续优化

这一轮从北京时间 2026-12-20 02:56:56 计时，计划至 12:56:56。启动时已有一个源码基线和一次经过校验的手动快照。每小时单独存一份，自动结束后不会注册开机启动。运行依赖本机保持开机、唤醒并且当前 Windows 会话可用。进程不会更改电源计划。

## 在哪里看结果

本轮可从 [交付说明](../../.win/ai/overnight/20261220-025656/DELIVERY.md) 开始，查看真实墙钟、介入原因、统计范围和未达标项。[实战回放](../../.win/ai/overnight/20261220-025656/FIELD.html) 支持按角色逐步查看。双击 [Play-Expedition.cmd](Play-Expedition.cmd) 可从存档副本继续。

封存后可在仓库根目录执行以下命令复查。第一条会重算统计文件，不改变数据库。第二条校验归档角色，不启动游戏。

```powershell
py.exe -3.13 -B overhaul/ai/field_metrics.py 20261220-025656
py.exe -3.13 -B overhaul/ai/resume_field.py --batch 20261220-025656 --check
```

本轮目录是 `.win/ai/overnight/20261220-025656/`。不需要启动正式角色即可查看。

| 文件 | 用途 |
|---|---|
| `REPORT.html` | 双击即可查看的离线报告，按职业和构建版本筛选，图表支持鼠标或键盘左右键选择楼层。点击刷新读取最新生成的一份 |
| `REPORT.md` | 已完成和未完成楼层、同一版本的候选对比、近 14 次测试 |
| `progress.json`、`active.json` | 最近一批完成时间、进程号、最近启动的测试和运行状态 |
| `clock.json` | 存档进程心跳、下一次保存时间、已经写入的压缩包 |
| `00-baseline.zip`、`01-hour.zip` 至 `10-hour.zip` | 开始前源码及各个整小时的源码和测试证据。小时包内有 `manifest.json`，包含计划时间、实际保存时间和文件校验值 |
| `history.jsonl`、`pairs.jsonl`、`ranking.json` | 各批结果、配对关系、各职业当前推荐。跨代码版本的配对不参与筛选 |
| `AUDIT.md`、`audit.json` | 离线核对已关闭的 SQLite 库、各职业养成回执和中断前 12 条战术与承伤事件。核对时间独立标注 |
| `QA.sqlite3`、`archive.json` | 多职业、跨副本的核对汇总库，以及上次汇总时间、会话数、事件数和全量核对标记 |
| `runs/` | 每次运行的实际报告和启动日志。完整 SQLite 库保留在各报告指向的 `.win/ai/fixture-*` 独立目录 |
| `HALT.md` | 如果出现超时、引擎故障或数据异常，记录停测原因和现场目录 |

每个压缩包只含 `overhaul/ai/` 下的开发文件和当时已有的文本证据。不会打包本机控制令牌、正式角色、原版资源或反复复制数据库。若要恢复某版，先把压缩包展开到新目录，对照其中的 `overhaul/ai`，确认差异后用项目构建命令重新生成运行副本。

## 运行原则

- [nightshift.py](nightshift.py) 只使用测试档副本，串行运行实际游戏，每次启动前检查是否存在其他 AI 控制端。启动后在本机执行，不调用远程模型或其他 Codex 实例。每次测试都重新载入当前代码。对照采用相同档案、交替顺序，战斗与后续地图保留原版随机性。
- [tuning.py](tuning.py) 从受限候选中比较引擎连续逻辑步数和让出主循环的时间、选敌、射程、追击、恢复。优先多测表现稳定的方案，再组合已出现收益的参数。每个候选至少要有 7 组同版同起点完成配对，至少 75% 胜出，配对耗时降幅中位数至少 3%。检查候选中断、自伤、死亡及探索覆盖、击杀、拾取、结束生命值。连续游戏使用角色公开信息。内部数据只用于游戏退出后的回归验证。
- 只有三职业的固定首层参与配对。科普尔废墟、隐藏层、比尔、三层连续清图、暂停响应和数据回放独立复核。默认只计原版探索可达区，暂缓密库和发光箱，测速副本不接护送。计时含本地通信、常规战斗、恢复、拾取、按配置加点和穿戴。冷启动与转场另计。
- 单层共享 10 秒预算，游戏引擎与外部计时器共同检查。到点停止后续游戏测试，保留中断记录，小时快照继续。未完成层和单独的首领战不计入整层耗时。机器休眠后错过的小时会留下缺失记录，不会补造历史快照。
- 本轮最多启动 720 个测试批次，配对之间按剩余时间分散执行。可用磁盘不足 15 GiB 时停止新增测试。不自动清理历史数据，不覆盖用户原战术或正式档案。

## 查看与采用

在项目根目录运行下列只读命令。

```powershell
$folder = '.win/ai/overnight/20261220-025656'
Get-Content -LiteralPath "$folder/REPORT.md" -Encoding UTF8
Get-Content -LiteralPath "$folder/clock.json" -Encoding UTF8
```

想主动结束本轮，可在本轮目录创建一个名为 `STOP` 的空文件。当前测试结束后停止排队。若只需临时预留测试机，可创建 `HOLD` 文件，等当前测试退出再操作，移走该文件后恢复。小时保存计时独立进行。

已载入游戏时，可显式选择本地验证过的对应职业参数。该选项使用随附职业预案，和自定义 `--policy` 互斥。未达到筛选标准时仍采用默认预案 `stock`，代码版本不匹配则拒绝应用旧结果。

```powershell
.\overhaul\ai\Mission.cmd clear --levels 1 --seconds 10 --develop --tuned 20261220-025656
```

## 单项复测

```powershell
py.exe -3.13 -B overhaul/ai/verify_stream.py --repeat 3
py.exe -3.13 -B overhaul/ai/verify_commands.py --port 17648
py.exe -3.13 -B overhaul/ai/verify_tactics.py
py.exe -3.13 -B overhaul/ai/night_report.py 20261220-025656
py.exe -3.13 -B overhaul/ai/audit_night.py 20261220-025656 --full
```

第一条在已关闭副本上回放报表和写入。第二条会启动独立测试游戏。请勿在其他测试正在计时的同时运行吞吐对照。

第三条用构建自带的 minilua 校验战术与已知地形走位。第四条从测试结果重新生成 HTML。运行中由本地 `--watch` 进程在数据变化后更新 HTML，并按小时包内的清单逐项核对文件。网页只使用内嵌的数据和本地文件，无需登录或启动游戏。若将 HTML 单独复制到其他位置，仍可查看图表，但要打开原始记录或压缩包还需保留原来的相对路径。

最后一条用只读方式逐个核对历史批次的独立测试档，省略 `--full` 时复用文件大小和修改时间均未变化的已通过结果。任一库异常时，命令返回非零，并在 `AUDIT.md` 列明批次。完整性检查覆盖原版事件钩子产生且已声明的事件流。未插入记录点的内部逻辑无法通过此检查验证。回执表示本地批处理的结果，不表示 Codex 收发次数。

## 复盘与导出

`QA.sqlite3` 汇总本轮所有经核对的已关闭独立游戏副本。它保留成功、未清完和单独的首领战、指令测试。纯回放没有新会话。归档只在离线复核时进行，运行中的角色无法调用它。小时包只含统计和构建文件，完整数据库另存一份。汇总时会校验源库标识、文件版本及新事件的逐字段一致性，每个副本独立提交。迁移时请等待汇总完成，确保 `archive.json` 已更新且没有未合并的 WAL 内容。

| 视图 | 主要内容 |
|---|---|
| `qa_floors` | 批次、职业、版本、试验方案、层号、耗时、完成标志、中断、行动、击杀、已知格。早期版本的休息次数可能为空 |
| `qa_actors` | 当前会话内各单位的最近属性。用 `run,unit` 联结，初始属性与变化在 `qa_events` 的 spawn 和 profile 事件中 |
| `qa_actions`、`qa_tactics` | 实际消耗能量的行动和战术决策。瞬发技能与普通行动可能共用一个行动编号 |
| `qa_hits` | 伤害学校、原始值、减免、护盾、实际生命损失、过量及归属 |
| `qa_growth`、`qa_events` | 去除短期操作票据的养成回执和原始事件全文。按 `session,seq` 可定位源库同一条事件，汇总库的 `id` 会重排 |

可在 SQLite 客户端运行以下查询。全部时间线包含转场与中断，清层速度只统计 `complete=1`。

```sql
SELECT hero, zone, depth, COUNT(*) AS samples, SUM(complete) AS cleared,
       ROUND(AVG(CASE WHEN complete THEN seconds END),3) AS mean_seconds
FROM qa_floors GROUP BY hero, zone, depth;

SELECT seq, tick, action, kind, data
FROM qa_events WHERE batch=234 AND action>=295 ORDER BY seq;
```

从项目根目录运行。首条更新汇总并全量复核，省略 `--verify` 时增量核对。后两条导出已有汇总。可选表名为上表去掉 `qa_` 前缀的部分。`--trial` 可限定批次。生成文件在 `.win/ai/exports/20261220-025656/`，同名导出文件会更新。CSV 为容易被电子表格解释成公式的文本加单引号，JSONL 保留原始标识。

```powershell
py.exe -3.13 -B overhaul/ai/archive_night.py 20261220-025656 --verify
py.exe -3.13 -B overhaul/ai/archive_night.py 20261220-025656 --export floors --format csv
py.exe -3.13 -B overhaul/ai/archive_night.py 20261220-025656 --export events --trial 234 --format jsonl
```
