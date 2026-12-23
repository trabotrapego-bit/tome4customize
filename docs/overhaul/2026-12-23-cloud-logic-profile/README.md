# 云端逻辑长尾、锁等待与粒子提交队列

用户关注不同机器的实际性能：同 400 Boss 第 0 tick 存档、Linux Xeon Platinum 8573C（SDL 9 个 CPU、8 粒子 worker）、LuaJIT 2.0.2、100% 粒子密度、1920×1080 软件 OpenGL。用第 0/1/10 tick 指纹检查实际战斗；旧 Windows Ryzen 9800X3D / RTX 5080 focus-400 仅作历史类别对照（非同档）。

## 诊断：逻辑耗时并不等于 AI 耗时

在固定存档的第 1–10 tick 增加诊断测量：高精度墙钟、主线程 CPU clock、进程 CPU clock；Lua 最内层调用独占计时；主线程等待粒子新增、销毁、绘制 mutex 的时间及次数。CPU 数值是 CPU 时间而非总墙钟，锁等待可能与分类的 particle_native 重叠，不重复相加。测量仅在显式 profile 模式开启。

| 前 10 步 | 正常输出 | 暂停主线程 Lua debug print |
| --- | ---: | ---: |
| 逻辑墙钟 | 17.923s | 17.062s |
| 主线程 CPU | 14.252s | 14.199s |
| 进程 CPU | 31.754s | 29.569s |
| 主线程提交粒子锁等待 | 3.501s | 2.707s |
| Debug print 独占 | 0.128s | 0.004s |
| 总墙钟 | 20.470s | 20.220s |

两次起点与第 1 步指纹相同，第 10 步分叉；静音并非可靠大幅提速方案，直接测得 debug print 占约 0.7% 逻辑时间，因此保留原输出行为。

首次重负载 step 1：墙钟 4.325s，主线程 CPU 4.238s（98%）；AI decision 0.900s，projection 0.759s，vision 0.436s，talents 0.321s，particle_shader 0.308s。step 10：墙钟 6.512s，主线程 CPU 6.163s，projection 1.147s，decision 0.947s，ground 0.438s，vision 0.419s。在 step 2–9 等较轻逻辑步中，提交粒子 mutex 等待变成主导。例如 step 8 为 0.814s，其中 add wait 0.664s。合计 3.501s（前 10 步逻辑的 19.5%），对应 4,822 次提交。

历史 Windows focus-400 的第一回合 logic 4.349s（不同阵容及引擎历史状态），粒子 native 5.915ms/5320 次，projection 0.667s，decision 0.349s，vision 0.343s。该机 CPU/GPU、线程数量以及实际战斗不同，不可用这一比值精确分解硬件或软件因素；云端测量直接确认了额外 mutex 等待及 AI/投射/视野主线程计算量，软件 OpenGL 的部分 Shader/图像准备也同步发生于 logic。第 1/10 步 CPU 接近墙钟说明它们并非主要在等待粒子或输出。

## 改动：异步发布，不减少发射量

此前 `thread_add` 和 worker 更新整个粒子系统链表共用同一个 mutex。主线程创建发射器时可能必须等待一轮较长的遍历结束。现在每 worker 增加短锁 pending 链表；主线程完整初始化节点后 LIFO 发布，worker 在下一次正常 keyframe 获得自己的原 mutex 后，将 pending 队列 O(1) 接到活动链表头部。批次内新发射器顺序与 legacy head insert 一致；不改发射数量、粒子密度、材质、运动、寿命、顶点或随机数流。待初始化节点亦保留原 lifetime mutex，GC 可在原锁保护下将 node.ps 置空；worker 在正常 drain 或关闭时清理未初始化及取消节点。

`TE4_PARTICLE_QUEUE=legacy` 保留旧插入代码的对照/回退，默认为 queued。如果个别 pending mutex 创建失败，该 worker 仍走旧插入；原线程生命周期不变。

## 复现

```bash
# 固定 v4 fixture，不重新生成 400 Boss
python3 overhaul/benchmarks/randboss/run_fixture.py --fixture /absolute/path/to/home --count 400 --ticks 10 --densities 100 --profile
TE4_PARTICLE_QUEUE=legacy python3 overhaul/benchmarks/randboss/run_fixture.py --fixture /absolute/path/to/home --count 400 --ticks 10 --densities 100 --profile
TE4_PARTICLE_QUEUE=queued python3 overhaul/benchmarks/randboss/run_fixture.py --fixture /absolute/path/to/home --count 400 --ticks 30 --densities 100 --profile
TE4_PARTICLE_QUEUE=queued python3 tools/linux/smoke.py --rng-isolation-density 100
TE4_PARTICLE_QUEUE=queued python3 tools/linux/smoke.py --rng-isolation-density 25
```

`CPU_STEP`：tick、墙钟 ms、主线程 CPU ms、进程 CPU ms、add/free/draw 等锁等待 ms、对应调用次数、Lua heap KB。 `PROFILE_COST`：tick、独占类别、毫秒、次数。所有输出之外的 diagnostics 时间扣除；性能指纹门槛仍保留。

## 改动后的第一轮结果与锁交接

单独提交队列将 10 tick 内提交锁等待从 3501 ms（初始诊断）降至 1.25 ms（5071 次提交），但主线程 GC 回收的 worker 锁等待增加到 1810 ms。若只报告新增等待会误导。

第二个改动：仅 queued 模式下，如果主线程 GC 正等待粒子 lifetime mutex，worker 在当前**单个发射器**处理完成后释放锁并主动 yield，再重新获取、继续活动列表；无等待时保留原连续遍历。不允许 legacy 直接向活动列表插入的模式使用中途交接，避免改变列表链接。Main GC 持有原 lifetime mutex 时仍只清空 ps 指针，不删除 worker 的节点，因此 worker 暂停时保留的 next/prev 节点指针有效。支持 `TE4_PARTICLE_GC_YIELD=0` 作为独立回退。

| 诊断样本 | 前10步逻辑墙钟 s | 前10步主线程CPU s | 创建锁 ms／次数 | 回收锁 ms／次数 | 第10步活 Boss |
| --- | ---: | ---: | ---: | ---: | ---: |
| 旧锁（初始诊断） | 17.923 | 14.252 | 3501.16 / 4822 | 0.13 / 2088 | 313 |
| 旧锁（同二进制回退） | 17.926 | 15.821 | 1949.61 / 4931 | 0.10 / 2105 | 314 |
| 仅队列 | 16.296 | 14.285 | 1.25 / 5071 | 1809.97 / 2814 | 232 |
| 队列 + GC 交接 | 16.670 | 16.326 | 1.58 / 4931 | 18.13 / 2109 | 314 |

**旧锁回退与队列+GC 交接样本在 tick 0/1/10 的状态与 SFMT 指纹都相同**，10 tick 逻辑从 17.926s 降至 16.670s（-7.0%），两类主线程锁合计 1949.71 ms → 19.71 ms（约 -99.0%）。同轨迹采样点、相同 4931 次提交，比单独旧/新全场观测更接近可归因对照；没记录每一中间步，仍不能推广到 12 回合全程。仅队列和带交接两次 30 tick 耗时 44.84/56.54s，敌人数量和路径不同，禁止相减当作交接退步。

**画面同步范围：** 粒子原先异步处理动画 keyframe，新增队列仍在 worker 下一正常 keyframe 起始 drain，不增加人工固定的延迟步。游戏投射目标、命中、伤害与地图效果结算不经过新队列；`Map:displayEffects` 从逻辑效果 `seen_grids` 绘制地面 overlay 的路径未改。并非所有技能视觉都由该 overlay 提供，需核验首次实际绘制和粒子迟到情况，而不是把逻辑一致直接当成画面一致。补充修复粒子尚未初始化时位置 shift 的 no-op，初始化后绘制和 worker 释放数组共享同一 buffer mutex，防止重用/异步生命周期导致读取已释放的顶点。

## 视觉检查发现固定存档基准缺陷

初次 saved-view 视觉统计，旧式提交与新队列+交接分别提交 5178/4931 个发射器，但首绘各仅 3 个，均为提交后 1 次 display 回调。检查实际 `game.teag` 的 Map.seens，只有旁观者隔墙小室的 9 个格子；读档后 arena 内 0/540 可见，视口仅覆盖 360/540。故该结果无法证明完整战场特效同步。原 v6 六场低视野结果仍保留为共享起点的逻辑压力观察，绘制/FPS 不再解释成原 Windows 的完整显示场景。

修复仅针对 fixture：重新恢复 arena 540 格的 see/lite/remember 与中心视口，原游戏正常视野逻辑不改。第一轮仅初始 540/540，随后玩家自动相机跟随使断言失败；明确标为无效，修正 spectator 固定相机，逐帧记录 `VIEW_FRAME` 且在显示之前检查覆盖。保留 `--saved-view` 供复现旧视野。完整视野对照待复测后才能报告。

最终安全检查：在 pending 128 个发射器未初始化时 shift 并取消，GC 后 pending 已清零，36 个实际发射器（Lua/packed/native）均在两种密度实际运行；RNG、自动战斗测试、存档 CRC 及重载通过（100%/25%，见 final-smoke100/25.json）。正常地面危险 overlay 绘制直接使用逻辑 `seen_grids`，没有经过粒子队列。帧内首次绘制遥测仍需验证可见性正确的情形。

## 完整可见性下的视觉短测（同逻辑轨迹采样）

固定相机后，legacy/queued 两场都完成 3 tick，实际每个被测 display 回调的 arena 可见性与视口覆盖均为 540/540，tile 48px。tick 0/1/3 的状态、战斗 RNG 指纹、存活和投射物/效果计数均相等，提交的 1,809 个发射器数量也一致。首次实际向 GL 提交非空粒子的 draw 帧统计：

| 指标 | legacy | queued + GC 交接 |
| --- | ---: | ---: |
| 第1逻辑步后的首次绘制系统 | 290 | 291 |
| 第2逻辑步后累计首次绘制系统 | 391 | 389 |
| 提交后 1 次 display 回调首次绘制 | 375 | 374 |
| 提交后 2 次 display 回调首次绘制 | 16 | 15 |
| 最长已观察首次绘制间隔 | 2 帧 | 2 帧 |
| 平均已观察首次绘制间隔 | 1.041 帧 | 1.039 帧 |
| 3 tick 逻辑时间 | 6.930s | 7.346s |
| 3 tick 绘制时间 | 7.717s | 8.372s |
| 3 tick 总墙钟 | 14.662s | 15.738s |

未观察到队列新增的首次绘制延迟；这不是所有粒子/所有技能的逐像素同步证明。未绘制的系统包含尚未初始化、生命周期已结束、粒子不能显示或被遮蔽等情况，不将未绘制统计误称丢帧。完整视野的软件渲染令绘制本身成为长停顿（约 2.6–2.8 秒/次），此三步的旧队列提交锁等待合计不足 0.5 ms，新队列也不足 0.5 ms。于是原 saved-view 场景中节省的 worker 锁等待并未在这个短场景出现；新队列单次墙钟反而较长 7.3%，仍需重复完整视野配对测试再评估后期高负载的实际总耗时。CPU 主线程 AI / 投射 / FOV 的真实成本仍须优化。在实际 GPU 较快、worker 相对繁忙的环境，锁交接可能更重要，但须在同档 Windows 实测检验。

详细每帧 `VIEW_FRAME` / `VISUAL_FRAME` 与逐步 `TRACE` 见 `data/full-view-*.tsv`。两种密度 final smoke 和完整视图短跑均成功，没有异步崩溃；未进行全 120 tick 像素/危险区域特效帧验证或 Windows GPU 检验。保留环境变量回退开关。
