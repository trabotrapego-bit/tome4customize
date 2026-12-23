# v10 固定存档轨迹分叉排查

## 证据
- 云端从 v9 累积补丁和固定 fixture 重建，原始仓库 1db31a2c，存档 SHA256 见 data/source-hashes.json；原始存档逐文件校验及 ZIP CRC 检查通过。
- 同一 executable/源码、100% 粒子密度、同存档、无额外剖析：A/A 第 0–9 tick 的状态摘要及 SFMT 状态相同，第 10 tick 各剩 283 / 275 Boss，第 12 tick 227 / 211。由此确定 v9 A/B 第 10 步分叉并非仅发生在优化开关之间。见 data/v9-aa-12.log。
- 过滤非战斗打印、时间戳、shader 生命周期后，第 10 tick 最先看到的战斗日志差异为一次额外的 Spikes of Decrepitude 闪避，随后 Gloom 状态抽样分叉。见 data/first-combat-difference.txt。Spikes 用 projectCollect 得到 Actor 对象为键的表，再 table.keys 取出顺序，用 rng.tableRemove 抽取；对象地址决定 hash 遍历顺序，随机索引相同也可能选到不同敌人。此处是明确的不确定性来源，未用原始非插桩运行逐个记录当时被抽取对象来证明唯一根因。
- 单独的 Lua RNG journal A/A 两次在第 10 tick 完整状态相同，21,295 个非 display Lua 随机调用全部一致；两次 display 都额外调用两次 GameState.playAmbientSounds 的 gameplay rng.chance，参数分别 43/22 和 40/20，均返回 false。它们受 nb_keyframes 影响，真实显示/音频调度可能改变 RNG；此次恰好未产生后继差异。老版环境音即使无音频也抽样。诊断 wrapper 自身改变了轨迹（与无 wrapper 第 4 tick 起不同），因此不能将不同插桩组混作性能或状态对照。
- 第 10 tick 从原本只更新形状切换到完整地面伤害结算，加上大量 actor actBase，故特别容易放大首次细微差异。其间随机调用必须按相对 turn、阶段、调用点、实体身份、调用序号和参数/返回值比较。

## 本轮修复
- 游戏表现专用 rng.visual / visualRange / visualFloat（依赖现有原生 visualCall；旧 native 无功能时兼容回退）。仅隔离明确的画面飘字初速度、镜头抖动、环境音和音效版本选择；保留物理/法术命中、伤害、AI、触发回调、视觉生成和音效播放逻辑。固定起点后新战斗轨迹会因移除表现抽样而不同，旧战斗轨迹不可作为同轨迹加速对照。
- 新 table.actorGridKeys 对 Map.ACTOR 单格唯一占位的收集结果按 x/y 排列，Spikes 与相同模式的 Souleater 使用它；抽样仍为 rng.tableRemove，无放回等概率。没有对所有 pairs 全局排序，也没有改动战斗数值。
- run_fixture.py --rng-audit-from N 可在第 N tick 前安装诊断，记录 Lua 可见 RNG 调用/阶段/实体身份/参数/返回值，附带上述两类目标抽签的候选顺序及结果。compare_rng.py 对齐首个不同事件。此日志为 Lua 调用序号而非底层 SFMT 原始字序号，C 端和已被捕获为局部变量的调用必须通过 RNG 状态摘要或后续原生插桩追踪。诊断不能用来直接计算正式性能。
- --presentation-checks 用 20 个不同 nb_keyframes 的环境音调用（真实抽样分支，声音播放替身）以及飘字速度抽样验证 gameplay RNG 状态字节完全不变；正/逆插入 400 个真实存档 Actor 的表验证相同的候选顺序。测试后恢复原始保存的 RNG 状态。

## 复现
```sh
python3 overhaul/benchmarks/randboss/run_fixture.py --fixture path/to/fixture/home --ticks 12 --densities 100 100 25 --trace-every-step --presentation-checks
python3 overhaul/benchmarks/randboss/run_fixture.py --fixture path/to/fixture/home --ticks 10 --densities 100 100 --trace-every-step --rng-audit-from 10
python3 overhaul/benchmarks/randboss/compare_rng.py run-1-100/rng.tsv run-2-100/rng.tsv
```


## 第一轮修复后的复测（v10 r1）
100%、100%、25% 粒子密度三个克隆均通过专项 preflight，并逐步一致到 tick 10（281 Boss、340 actor、424 projectile、32 map effect，两处摘要完全相同）。旧 v9 在 tick 10 即分叉。r1 在 tick 11 又分叉，三次剩余 Boss 分别 243 / 227 / 235，故全程确定性尚未验收。详见 data/v10-r1-aa-density-12.log。

过滤临时 UID 后，tick 11 的首个战斗日志语义分歧出现在 Deusale 施放 Rethread：首个命中相同，后续连锁命中不同（data/r1-next-combat-difference.txt）。Rethread 同样以 Actor 对象为键维护 affected，table.listify 后随机取索引；另外三处同构的连锁技能（spells/air、psionic/projection、psionic/augmented-striking）也存在这个模式。r2 将四个候选列表改为 table.actorGridKeys，保留第一目标、候选筛选、随机取样数量和无放回抽样；省去每候选一个 {actor,value} 小表。只改经源码确认的这四处同构链，不改普通 pairs 的全局语义。

### 下一阶段性能定位
v9 三步已存剖析显示排他耗时 decision 986.7ms、vision 499.4ms、talents 385.6ms、真实投射顶层 297.0ms、tactics 205.4ms、普通 map_update 117.0ms/6229 次、真实投射内部 map_update 64.4ms/438 次、真实投射 ailments 76.8ms/6595 次。先以同轨迹作为门槛。
- 旧 use_tactical 在 activated/sustained/no_npc_use/CD 检查前就可能调用动态 tactical、target、requires_target、range、radius。按不可用原因分组计数、计时，独立记录动态回调及随机抽样；只提前排除静态、无副作用的候选。已有 aiGetAvailableTalents 走不同路径，不能把两者的冗余假设混用。
- 实际伤害层按 offence/mitigate/conditions/ailments/map_update 分阶段，监测每次状态修改和地图更新的原因、地图格子、是否改变状态；仅优化可证明冗余的更新。禁止跳过真实伤害触发或缓存具有 RNG/状态副作用的回调。
- 若仍分叉，先比较最早状态/RNG 摘要差异；用 compare_rng 检查调用点/参数/对象/结果，记录目标抽签候选顺序；若 RNG 序列相同而命中对象不同，查对象键哈希遍历/距离平局；若字流变化且 Lua 日志无法解释，再加入原生 SFMT draw ordinal 和调用点。观察到临时 projectile UID 在已匹配 tick 前不同，比较时不将这些数字视为稳定身份。

## r2 实测验收
固定 400 Boss 存档，100% → 25% → 100% 粒子密度，独立三次完整 12 tick，全部 save_bytes_identical=true、initial_state_equal=true、trace_equal=true。第 0–12 tick 状态摘要、SFMT 状态、Boss/actor/projectile/map_effect 数全部相同。第 10 tick 均剩 281 Boss，第 11 tick 246，第 12 tick 239（298 actor、816 projectile、39 map effect）。见 data/v10-r2-aa-density-12.log。
这是 12 个逻辑步（约 1.2 普通回合），不是正式 120 tick/12 回合全程验证。当前摘要覆盖固定 roster 的位置、生命、能量、CD、持续技能和活动 actor 顺序；投射物/地图效果目前只计数，完整状态细节仍可增强。未验证 Windows/GPU、120 tick、不同工作线程数、不同运行时。由于表现 RNG 隔离改变了从第 1 tick 起的旧战斗轨迹，不用 v9/v10 的全程逻辑时间算优化百分比。

### 技能评估调用点校正
在真实 400 Boss fixture 的首步，实际四种技能查询的调用点计数显示 improved_tactical.lua 为 6398 次，engine/interface/ActorAI.lua 为 3271 次，mod/class/interface/ActorAI.lua 为 1673 次，旧 tactical.lua 未观察到直接调用。此前对旧 tactical.lua 提前排除的建议不是当前场景主路径。improved_tactical.lua 第 500–567 行特意让冷却技能的 reach 参与所有攻击的射程分布、attack range 和移动决策，因此不能直接把冷却检查移到循环顶部；优先将静态 range/radius/requires_target 的取值内联/复用，保留统计与动态回调。增加 --talent-query-audit 计数/按不可用原因分类，用相同首步轨迹检验诊断是否扰动游戏；诊断时间不能作为正式性能。

最后一次定位测试实际首步匹配 r2 首步摘要/RNG。6390 次 improved tactical 直接 getter 调用（2130 组 requires_target/range/radius），其中 792 次为冷却（264 组、12.4%）、27 次非普通激活/持续模式；5842 静态 getter、548 动态 getter。全部被测 getter 的诊断累计 7.269ms，冷却相关仅 0.421ms（这不含后续移动统计、getTalentSpeed、onAIGetTarget 或复合 tactical 权重计算）。尽管调用数大，此处直接 getter 花费很小，不建议优先做早退，更值得分解真正的投射伤害、状态反应和重复 map_update。数据见 data/v10-talent-query-final.log。
