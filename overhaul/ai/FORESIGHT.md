# 危险动作的双进程试跑

可选工具 `foresight.py` 从已经校验的 AI 战局快照创建两个本机 ToME 进程。先试一个玩家动作，再等原版能量、敌人、召唤物、投射物和持续效果结算到下一次玩家输入。不同速度的角色走一步所用游戏时间会不同。主角色和试跑角色各用一份独立存档、一个端口和一个 SQLite 库。

普通远征保持单进程。工具不会接管已经在运行的角色。只在需要复核的危险节点启动，结束后返回结果。运行成本主要来自读取完整游戏和重新创建试跑进程。

## 在仓库根目录运行

```powershell
py.exe -3.13 -B overhaul/ai/foresight.py 20261220-145653 chronolith --orders overhaul/ai/examples/chronolith-clearance.json --seed 173012 --keep
py.exe -3.13 -B overhaul/ai/audit_foresight.py 20261220-145653
```

第一个参数对应 `.win/ai/overnight/` 下的批次名，第二个参数对应 `saves/` 下的存档名，省略 `.zip`。程序先核验清单和各文件摘要，拒绝复用已有同名工作目录。默认端口 17646 和 17647，分别可以从桌面访问主角色和试跑角色。使用 `--port 17650` 可以改为 17650、17651。

- 使用 `--keep` 时，保留在新建的 `.win/ai/trial-main-…/` 主档中。报告里的 `lead` 是档案名。可用 `py.exe -3.13 -B overhaul/ai/ai.py load --name Umbra --profile 档案名 --browser` 继续这个例子。省略此参数，测试副本退出时不另存进度。原始快照不会改写。
- 第一条命令会打印 `lookahead/时间.json` 的位置。第二条生成批次内的 `BRANCHES.html` 和 `branch-audit.json`，可离线对照选择、结算、伤害和耗时。跨批次或跨版本分析时请核对起点、版本和实际命令。试跑不计入正式远征的行动、战绩或等待时间。
- 返回码 0 表示计划中的动作通过比对。返回码 2 需要接管，详见 `status`、`needsCodex` 和各步的 `different`。参数错误会显示用法。异常会保存已有记录并退出。若保存需要先处理弹窗，主副本保持打开，按报错中的端口接管。程序不主动发消息给任何外部服务。

## 计划文件

可传入单步对象，或按顺序列出 1 至 32 步。每步按优先级给 1 至 6 个候选。移动用小键盘方向，等待用 `wait`。技能使用原版技能标识，`aim` 可取 `self`、`nearest`、`boss` 和 `escape`。撤离依赖原版玩家可见的合法落点预览，当前支持幽灵行走和翻滚。只使用玩家已知的地面和可见目标。没有可用技能、资源不足、冷却中或指令重复时跳过。

```json
{
  "minLife": 0.50,
  "maxLoss": 0.15,
  "minBossDistance": 2,
  "choices": [
    {"label":"法力涌动","verb":"skill","skill":"T_RUNE:_MANASURGE_3","aim":"self"},
    {"label":"撤离","verb":"skill","skill":"T_GHOST_WALK","aim":"escape"}
  ]
}
```

`minLife` 采用本步与职业默认保护线中更严格的值。有效生命比例等于（生命值 − 死亡线）除以（最大生命 − 死亡线）。`maxLoss` 限制该比例在单步内的净下降，不包含已吸收的伤害。可选的 `minBossDistance` 用横纵坐标差的最大值，要求结算后与每个可见敌对首领相隔指定格数。负重超限、窒息、错失落点、行动数异常或换区也会拒绝候选。

## 同步和失败处理

同一步的所有候选、主角色以及重放都使用同一个种子。下一步按固定序列取新种子。省略 `--seed` 时本次初始种子由系统生成并记入报告。禁止用更换种子来反复抽取有利结果。显式配对指令会重设模拟线程自己的原版 SFMT 和 Lua 随机序列并清除正态抽样缓存。未启用该模式时继续使用原版随机流程。显式设种会改变相对自然游玩的后续随机序列。

候选被拒绝后，主角色原地等待。新试跑进程从同一快照重放已核验的命令，每一步都要通过同步检查。候选用尽时返回 `exhausted`。中途重放偏离返回 `replay-mismatch`，主档变化返回 `main-changed`。真正发出主命令前，先在本机写入步骤和候选编号。主命令只发一次。超时、指令结果不明、原版引擎故障和主副本分歧都会打断后续执行。

策略只根据公开观测选择候选。同步检查在主动作完成后对照双方公开状态和只供一致性检查的结算摘要。摘要包含本步随机数消耗量和已记录的行动、技能、伤害、治疗、效果与死亡事件。分歧时主动作可能已消耗能量，程序不会自动重发或回滚该动作。机制不能保证隐藏状态、所有随机源或任意长的事件序列完全相同。

## 复核

进入设种模式后，画面重绘另用独立的 SFMT 随机序列和正态抽样缓存。快捷栏检查“隐匿”是否可用也会掷骰，隔离后不再因刷新次数改变模拟的掷骰顺序。命令执行期间还暂停按帧触发的环境音。正式远征不自动注入种子。遇到混乱等状态时，即使技能指令消耗了能量，也要核实原版 `postUseTalent` 回执。未确认施放则以 `skill-unconfirmed` 拒绝候选。

### 复现同档对照

在工作区根目录运行以下命令。示例读取已有的弓箭手快照，在全新的临时档中重放。每对使用同一个种子序列和相同策略，不同对使用不同序列。控制器也覆盖养成服务发出的换装和加点指令。只有名称以 `fixture-defense` 开头、同时具有 `.disposable` 和 `fixture-seeds.json` 的测试档会自动接收测试种子。

```powershell
py.exe -3.13 -B overhaul/ai/verify_rng.py
py.exe -3.13 -B overhaul/ai/verify_defense.py 20261220-161423 arrow-road-end --replicas --pairs 3 --seed 173012 --route 'Hidden compound' --orders .win/ai/overnight/20261220-161423/arrow-replay-orders.json
py.exe -3.13 -B overhaul/ai/seed_audit.py 20261220-161423
```

`seed-audit.json` 的 `equalEvents` 比较已记录的行动、战斗、拾取等事件，`strictMatch` 还检查每条指令的取数次数和同步摘要。相同的行动总数、相同的事件列表都不能单独证明模拟没有分歧。

要追查分歧，先用 `py.exe -3.13 -B overhaul/ai/build_ai.py --candidate` 构建独立诊断程序。上面的路线命令改成 `--pairs 4`，追加 `--draw-trace --display-pairs`，仅测到首站入场。两个种子各运行两对，交替使用共享与隔离的重绘随机流。每批次最多追踪前 512 个随机数所对应的 Lua 调用位置，最多八批。只在本地测试目录保存。执行 `py.exe -3.13 -B overhaul/ai/probe_audit.py 20261220-161423` 生成 `probe-audit.json`。候选版本、未配对记录与正式远征分开统计。

运行 `py.exe -3.13 -B overhaul/ai/verify_foresight.py` 测试状态变化、提交超时、候选耗尽、拒绝后的重放、保护线与巡逻队配置。实际游戏另可运行 [恢复与撤离](examples/chronolith-clearance.json)、[连续技能](examples/chronolith-chain.json) 和 [受伤后换招](examples/chronolith-branches.json)。[移动样本](examples/known-steps.json) 对应 `hidden-third`，只用于验证同步。
