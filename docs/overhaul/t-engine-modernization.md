# T-Engine 现代化（云端第一阶段）
基线：仓库 main `1db31a2b937472877cd4e6c4a61b15d57586bc02`，ToME 1.7.6 / TE4 core 17。

## 目标
保留当前改版的规则、Lua 模块接口和原版参考，逐层解除引擎的历史技术负担：
1. 可复现构建与自动实机回归；云端独立验证，不依赖 Windows 交互。
2. VM 升级：LuaJIT 2.0.2 → 2.1。移植 T-Engine 自定义的 VFS 加载、禁止 package 原生动态加载器，以及 `table.sort(t,"field")`。旧 VM 保留，候选使用单独档案。需验证 C API、存档字节码、自定义 LoS/寻路、序列化、Lua/粒子线程、所有职业和回放。
3. 原生层：从 SDL 1.2 兼容包装逐步迁至 SDL2；修复编译器发现的类型错误，补内存与资源生命周期测试、ASan/UBSan。SDL3 应作为 SDL2 基线稳定后的独立迁移。
4. 渲染分阶段：把固定管线 GL 状态/即时绘制封装为渲染接口，再增加现代 GL 后端（VBO/VAO、批量纹理提交、Shader 版本，保持同样画面和输入坐标）。禁止同时改变粒子密度、画质和战斗随机数；先对照既有混战基线。
5. 性能：以真实回合等待为首要指标，既有 [粒子性能报告](2026-12-23-particle-performance/README.md) 定位到光系粒子的 Lua 生成/字段取值、补算动画顶点，以及战斗范围结算。分别测量保持画质的优化与可选画质降级。不要一次性重写整个引擎。
6. 最后迁移 Windows 资源打包和全套实机测试，验证与原 Windows 入口一致再默认切换。

## Linux 构建
Debian/Ubuntu 可安装：
```bash
sudo apt-get install build-essential cmake ninja-build python3 \
  libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev libx11-dev \
  libgl-dev libglu1-mesa-dev libopenal-dev libvorbis-dev libpng-dev
./tools/linux/build.sh
python3 tools/linux/smoke.py
./tools/linux/play.sh legacy
```
当前 CMake 验证范围为原生 Linux x86-64；Windows 保持 `Build-Overhaul.cmd`。云端无管理员权限时，可以把发行版开发包解压到独立前缀，再用 CMake prefix/include/library 路径指向它们。游戏使用独立 .linux 档案，测试模式默认 SDL offscreen + 软件 GL + null 音频。

## LuaJIT 2.1 实验构建
```bash
python3 tools/linux/prepare_luajit21.py
TE4_BUILD_DIR="$PWD/.linux/build21" ./tools/linux/build.sh \
  -DTE4_LUAJIT21_ROOT="$PWD/.linux/luajit21"
python3 tools/linux/smoke.py --exe overhaul/bin/Debug/t-engine-luajit21
./tools/linux/play.sh jit21
```
脚本下载官方 LuaJIT 的固定提交 b82d612fe6d4d9901e63cb9fb9d7ddd201b03180，应用项目自己的补丁。两个运行时使用不相交的游玩档案。不要把原游戏的 .win 档案复制到候选目录。
- 旧存档中包含序列化函数的 LuaJIT 字节码（`__dump_fct`），2.0 与 2.1 不能假设彼此兼容。因此候选与旧运行时使用独立测试档案；最终默认切换以前必须实现并验证迁移策略。
- 旧的 JIT 调试 Lua 模块按 2.0.2 版本校验；候选的 JIT 调试/分析模块尚待一并切换，不属于现有游戏玩法回归。
- 本阶段不将 Linux 或实验运行时覆盖 Windows 的原有入口；未测试 Steam/在线及付费 DLC。

## 验证记录
Linux 基线：原生构建完成，真实游戏通过创建 Cornac Berserker、内置战斗规则回归、游戏/世界保存与重载。创建/测试/保存 20.221 秒；重载 9.104 秒。此数据是一次运行的过程时间，不用于宣称性能提升。原修复前引擎在 `sdl_get_modes_list` 崩溃，修复后进入模块并通过回归。

LuaJIT 2.1 候选：已经通过新建 Berserker、战斗回归、game.teag / world.teaw CRC、同版本重新载入。试运行创建/保存 38.662 秒、重载 34.686 秒；其他测试当时并行，禁止与旧基线时间作性能对比。下一步单独验证新增字节码 ABI 标记、旧档拒绝及双向读取保护。旧 VM 生成的样例存档中确认含版本1的函数字节码；候选 GC64 运行时生成版本2字节码。即使候选在首次尝试载入旧档时能进入地图，loadstring 可能静默返回 nil，不能据此视为迁移成功。

2026-12-23 续跑：两套 VM 最终回归（含真实 packed 粒子线程）均通过；双向及无标记旧档跨 VM 拒绝成功，存档哈希未变。新粒子路径降低光系飞弹生成/解码耗时，原始数据及完整说明见 [粒子生成器无表分配测试](2026-12-23-particle-packed/README.md)。

2026-12-23 第三阶段：将粒子定义加载、Lua/C 生成和更新的 SFMT 状态与游戏逻辑流隔离；修正正态分布 spare 样本跨流共享。专项测试与数据见 [粒子 RNG 隔离](2026-12-23-particle-rng/README.md)。完整混战仍须固定战前状态后配对比较。

2026-12-23 第四阶段：已存下 400 Boss 第 0 tick 的固定正常存档（含精确 SFMT 状态），三个克隆加载后、首逻辑步状态和 RNG 完全相同；第 10 步起同密度重复也分叉，应继续隔离镜头抖动、飘字、音效等显示随机调用，审计共享实体 UID 与迭代顺序。[固定快照与实测轨迹](2026-12-23-randboss-fixture/README.md)。

2026-12-23 v8：修复 FOV 距离栈临时值、敌我关系饱和快速路径、标准地图层检查器复用；专项与固定存档实测见 [CPU 逻辑优化](2026-12-23-cpu-logic-v8/README.md)。

2026-12-23 v9：AI技能预判与实际投射分开剖析，优化目标解析、空组评估、地形阻挡和透明范围收集；详见 [技能与投射判定](2026-12-23-skill-projection-v9/README.md)。
