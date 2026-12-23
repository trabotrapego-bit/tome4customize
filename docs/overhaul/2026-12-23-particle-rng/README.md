# 粒子与游戏逻辑 RNG 隔离（云端第三阶段）

基线：`1db31a2b937472877cd4e6c4a61b15d57586bc02` 与上一阶段 v2 补丁。
目标：保持现有粒子表现和游戏数值，让粒子数量、工作线程数及调度顺序不再消耗或重置游戏逻辑的 SFMT 随机数。

## 实现

- **游戏逻辑**：保留原 SFMT19937 算法、全局逻辑流和种子。视觉无关时原始随机字序列保持不变。
- **视觉流**：主线程粒子定义加载与每个粒子工作线程分别使用线程局部 SFMT 状态。视觉流独立初始化，无需向游戏 RNG 申请种子；无需在每个随机调用上加锁。主线程视觉流 ID 0，工作线程 ID 1 起，独立初始化。
- **两类入口都隔离**：在 `Particles:loaded()` 中，主线程也会执行 Lua 特效定义来获取纹理/Shader 元数据（例如 ward 顶层就有两个随机数）。使用 `core.particles.visualCall(f)` 作用域保护这一过程，支持嵌套、多返回值及 Lua 错误恢复；工作线程从 Lua 初始化前开始，到清理结束全部处于视觉流，包括 Lua generator / packed generator、C 默认 generator 与 updater。
- **正态分布缓存**：Box-Muller 的第二个样本原来由全局静态缓存跨线程共享，现随各流保存；显式 seed 清除本流缓存。整数、浮点、百分比、骰子、正态分布及 seed 都通过原有公开 RNG API。
- **兼容**：旧原生二进制无 visualCall 时仍可管理粒子定义，隔离功能需编译新引擎。当前粒子目录未发现 math.random / math.randomseed 使用；其他游戏系统中直接调用 math.random 及在调用粒子接口之前由游戏逻辑决定的随机参数不在本次修改范围。粒子定义没有改写，密度设置仍照常生效。

## 回归方法

1. 原版 SFMT.c 与新版分别编译向量生成器，种子 50127，各生成 250,000 个 32 位字，以 cmp 逐字节比较；见原始 SHA256。
2. 生产 SFMT API 进行并发回归：逐个比较主线程 250,000 个取值与无粒子基线，分别同时运行 1、4 个视觉线程，每线程 250,000 轮混合整数/有界/正态取值，并在中途重设视觉 seed。附加主线程嵌套、重设种子、正态缓存测试。两个线程数下 worker 0 的视觉输出哈希相同。此测试覆盖竞争情况，无需实际渲染。
3. 真实游戏创建 36 个粒子系统：12 个 ward（主线程初始化与 Lua named generator），12 个 bolt_light（packed generator），12 个 teleport（原生默认 generator）。每次从已知种子读取 128 组随机值，包含整数、浮点、正态、百分比、骰子；模拟视觉作用域嵌套与故意抛错，再比较创建与工作线程启动期间逻辑流。确认所有三个生成路径实际有活粒子；25% 与 100% 密度时 bolt_light 分别为 45 与 180 槽。随后保存/退出/重载并校验存档 CRC。
4. 重跑上阶段 packed/legacy 逐颗粒子一致性微基准。并行执行其他测试导致计时不可比较，只使用其输出一致性验证；不将此阶段数据当作整场混战 FPS。

运行：
```bash
cmake --build .linux/build --target te4-rng-isolation te4-package
.linux/build/te4-rng-isolation
python3 tools/linux/smoke.py --rng-isolation-density 100
python3 tools/linux/smoke.py --rng-isolation-density 25
python3 tools/linux/smoke.py --rng-isolation-density 100 --exe overhaul/bin/Debug/t-engine-luajit21
python3 tools/linux/smoke.py --rng-isolation-density 25 --exe overhaul/bin/Debug/t-engine-luajit21
```

首轮实机探针在建角后立即创建 36 个系统，首次贴图加载与自动保存阻塞超过原 10 秒期限，未观察到 worker 完整标记；直接的视觉作用域和创建测试均已通过。调整为建角后下一 tick 创建，延长探针期限，允许累计观察暂态粒子并在需要时重新创建，避免误判。

## 验证与下一步

原生逐值、并发、缓存隔离以及真实游戏的回归证据见 `data/`。实际游戏云端 Linux 使用 SDL offscreen 软件 OpenGL，检测到 9 个 CPU、启动 8 个粒子工作线程。Windows/Steam/DLC 未测试；旧 VM 的实际用户存档未接触。

这一步只解决粒子直接干扰游戏 RNG 的问题。完整战斗的可复现性仍需固定战前快照、同一 LuaJIT 版本、校验全部演员装备/技能/HP/位置以及每一 tick 的状态。旧 400 Boss 基准在相同种子下已有 5/400（不同密度）及 336/400（均为 100% 密度的两轮）初始角色记录不同；原因尚未确认。因此不得拿历史非配对试验估算本改动的战斗性能。下一轮先使用固定快照检查粒子密度与工作线程数的状态不变性，再分别测 step 1、10 和前三轮，加速反馈；发布前测满 12 轮。

| 实机运行时 | 粒子密度 | 36 个系统 / 序列检查 | 战斗回归 | 存档 CRC / 重载 |
| --- | --- | --- | --- | --- |
| LuaJIT 2.0.2 | 100% | PASS | PASS | PASS |
| LuaJIT 2.0.2 | 25% | PASS | PASS | PASS |
| LuaJIT 2.1 | 100% | PASS | PASS | PASS |
| LuaJIT 2.1 | 25% | PASS | PASS | PASS |

原版和新版 25 万个随机字节向量的 SHA256 完全相同；主线程在 1、4 个并行视觉 RNG 工作线程下分别逐值检查 25 万次，无差异。两个密度各运行于两套 VM，四个实机测试每次均观察到了 12+12+12 个活粒子系统。旧 VM 的 3 图块尺寸 × 5 轮 × 20 万颗粒子，每次 legacy / packed 路径字段逐字节与后续随机字一致。
