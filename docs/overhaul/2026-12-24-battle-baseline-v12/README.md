# v12：非战斗表现 RNG、固定混战轨迹与范围查询

## 基线约束
- 源档固定：400 名 50 级 Boss，seed 50127，turn 0，159600 有向敌对关系，原 game.teag SHA256 `4d8a4823cacc22a02711ba622f1f67b39b5d2765bb60ea31fa3e6f7da40d929c`。恢复前检查完整源清单、CRC、每个克隆 SHA；恢复后 540/540 全视野，1920×1080、48x48 图块、60 FPS 配置。
- 每 10 tick 为 1 回合；完整 120 tick=12 回合。新 RNG 隔离改变原有随机序列，不能直接拿旧全场时间计算性能提速率。
- Linux 云端软件 OpenGL（AMD EPYC 7763）；Windows/RTX 5080 待原生验证。先前 v11 同档30 tick单次输出仅供历史轨迹核对。
- 比较逻辑状态/RNG 摘要，投射物与地面效果数量；这并非全内存或所有游戏状态的证明。新增每个实际显示帧的完整 gameplay SFMT 状态字节比较，测试不能通过时立即失败；纯显示 RNG 调度不应改变战斗流。
- 不将游戏状态、掉落生成、AI、伤害、命中、技能回调的抽样直接改到帧驱动视觉 RNG 中。掉落与经济随机数仍需独立、可保存的 loot 域及专项行为回归后再扩展。

## 修复
- 扩展独立视觉流到角色随机声音、呻吟、死亡音效、表情、界面、随机贴图、天气/飞鸟/云层、闪电分支和粒子参数。死亡血迹按死亡事件固定抽样，避免帧变化影响血迹地形克隆的数量/位置及实体编号。
- 确认实际分叉：旧新 RNG 阶段一 100%/25% 0–9 tick 完全相同，tick 10 首次分叉（217 Boss 双方相同但 267/271 actor，完整 RNG 状态不同）。追踪到 Grave Mistake corpselight 的等距离拉拽顺序受 Actor 对象哈希遍历影响，先拉哪个敌人会影响后续阻挡、死亡和 RNG。修复该技能与同构 Gravitic Effulgence、Grim Shadow、Crepuscule、Rime Wraith 等：保留原距离优先与升降方向、用捕获的地图 x/y 决定平局，随机候选仍等概率。400 个存档实体的正反输入、距离档、升降序、随机抽签等专项验证。
- Windows 粒子实例化适配独立见 [Windows 报告](../2026-12-24-windows-render/README.md)。

## 诊断数据
- v11 原始30 tick 参考：data/v11-30-reference.json（单次33.593s，逻辑16.667s，渲染16.826s，137 Boss）。
- RNG 阶段一的30 tick及阶段二的12 tick 首差异均为 tick10，保留 JSON 证据；阶段二实际两个12帧显示周期均完整 SFMT 字节不变，独立 GL 地面与粒子读回通过。因逻辑顺序分叉，不能用来对照性能。
- 补丁后的 120 tick 新基准见下方结果。使用 `verify_baseline.py` 检查完整 tick 序列、场景/原存档和各次战斗摘要；不通过时不报告整场加速百分比。

### r3：三组完整120 tick观测
100%密度/透明缓存关闭 49.739s（逻辑18.101s，渲染31.279s，终局14 Boss）；25%/关闭46.248s（18.499s/27.454s，18 Boss）；100%/透明缓存开启51.271s（18.699s/32.259s，17 Boss）。全部三份源档完全一致，0–19 tick 完整状态/RNG摘要相同，20 tick出现不同状态；100%开启和关闭组在20 tick RNG仍相同，仅状态摘要不同。**整场未通过确定性门槛。** 三组共351个实际显示帧逐帧检查 gameplay RNG 状态完整字节均未变化。透明缓存开启组命中/未命中/溢出全部为0，说明实际 400 Boss 战斗未进入该缓存路径，不能宣称整场收益。完整逐步日志和验证器结果见 data/r3-120-*。

### r4 补充：日志和视图感知缓存
r3 20 tick 的扩大状态诊断会改变 Lua 分配行为并提前分叉到 tick3（不作为性能基准）。但源码另证实 `Game.logSeen/logVisible` 和纯图形 Map 更新调用玩家 `canSee`，隐身/潜行 cache miss 经 checkHitOld / rng.percent 消耗 gameplay RNG，并把观测结果写回真实感知缓存。r4 新增独立弱键 presentation visibility cache：优先复用已有真实感知结果，未命中时用 visual RNG 执行原有判定，只写展示缓存、日志不触发 sprite；自身/目标感知重置同步失效。测试使用真实隐身/潜行判定，验证展示缓存不污染真实 cache/不消耗 gameplay RNG，真实 canSee 行为保留。新增 `--state-audit-from` 是诊断专用，输出控制积累/状态/生命资源/地图效果 canonical digest 及目标专项数据；不能用于正式计时。

### r4 完整120 tick观测与可用的新基准
- 专项真实隐身可见性（chance=16.1967）通过，presentation cache 与 gameplay cache 分开，复用、双方失效和原真实判定通过。
- 100%/25% 两组各120 tick，显示116/117帧（合计233）全部 gameplay RNG 状态逐字节不变。100%墙钟53.449s、逻辑18.894s、渲染34.271s，25%墙钟50.525s、逻辑19.566s、渲染30.680s。终局16/20 Boss。
- 0–19 每步严格一致，tick20 两组实体数量和完整 gameplay RNG 均相同，但状态摘要不同，tick21 起 RNG 与数量也分叉。说明仍有逻辑顺序/隐藏状态待定位，不能宣称完整120 tick确定性。
- 将严格一致的0–19 tick 前缀固化为 `data/golden-prefix-19.json`。下一次性能变更首先使用同一原始 fixture 和相同100%画质，运行19 tick与这个 golden 前缀比较；仅在通过时比较这一段耗时。完整120 tick结果继续作为诊断观察。
- 复现：`python3 overhaul/benchmarks/randboss/run_fixture.py --fixture <原始home> --ticks 19 --densities 100 100 --render-modes both both --range-modes legacy legacy --trace-every-step --presentation-checks --render-cpu`；随后 `python3 overhaul/benchmarks/randboss/verify_baseline.py <PAIR_DIR> --ticks 19 --reference docs/overhaul/2026-12-24-battle-baseline-v12/data/golden-prefix-19.json`。正式配对时不启用 state/rng 日志或 GL readback。

### r5 找到第20 tick 的具体原因
同一随机数被 Suffer For Me 死灵分伤抽到不同召唤物，导致生命值和下一步行动差异。原 necroArmyStats 列表由动态实体 UID 或 Actor map 遍历生成，顺序不稳定。仅在 Suffer For Me 与同类召唤物随机回召两个抽签入口按地图坐标排序，脱离地图同名候选沿用 Level.e_array / Party.m_list 顺序；保留原候选集合、伤害比例及无放回 RNG 抽签。正反顺序及同名脱离地图候选随机序列专项通过。

**r5 新基准结果：** 100% 和 25% 粒子密度、全视野同源档，0–104 tick（104 个实际逻辑步，10.4回合）的状态、完整 gameplay SFMT 摘要及实体计数完全相同。tick105 首差异，双方均19 Boss/34 actor/81 projectile/15 effects，但状态及 RNG 摘要不同。两组实际显示119/120帧，共239帧完整 RNG 状态逐帧不变。120 tick 观测墙钟57.911/71.199s，逻辑21.286/24.565s，渲染36.277/46.271s；不能比较不同密度或首差异后的时间作为优化收益。实际机器有其它专项编译，墙钟亦仅供观察。

将最长已经通过的严格一致前缀保存在 `data/golden-prefix-104.json`，supersedes r4 19-tick 前缀（继续保留历史）。未来用原 fixture、`--ticks 104 --densities 100 100 --render-modes both both --range-modes legacy legacy --trace-every-step --presentation-checks --render-cpu` 同源两次，并 `verify_baseline.py <PAIR_DIR> --ticks 104 --reference .../golden-prefix-104.json`。先确定前104步完全相同；正式全120步仍需要定位105步，禁止将尾部数据视作严格配对。本轮完成了有证据的纯展示 RNG 隔离与已定位三种逻辑顺序修复，没有承诺所有潜在调用点或整场完全确定。

105 步定向诊断：第一行动 Ryek 两组均由(18,18)移至(19,19)；第二个 Alalle the halfling（目标 Ontri）在100%选 T_ATTACK，25%选 T_BARRIER，随后 Armoured skeleton warrior 选不同技能。下轮从104边缘记录 Ryek/Alalle 入出 SFMT hash、候选 actions 原始顺序、原有 tactical/speed/level/random multiplier 值及 CD/资源/控制状态，区分隐藏状态、候选顺序和实际随机消耗。不要全局排序，不重复无新增证据的整场对照。
