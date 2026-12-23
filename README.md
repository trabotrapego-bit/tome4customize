# ToME4 Overhaul · Windows 开发与测试

**项目接续：** [目标](goal.md) · [待办](todo.md) · [已完成](done.md) · [工作约定](AGENTS.md)

**[云端逻辑长尾与视觉首绘](docs/overhaul/2026-12-23-cloud-logic-profile/README.md)**：粒子新增/回收锁等待及完整战场视觉短测；此前低 FOV 绘制基准已勘误。

**[400 Boss 固定战前快照](docs/overhaul/2026-12-23-randboss-fixture/README.md)**：第 0 tick 正常存档、RNG 状态与三次读档轨迹校验。

**[粒子随机数隔离](docs/overhaul/2026-12-23-particle-rng/README.md)**：视觉流与逻辑流独立，原始 SFMT 序列、线程及实机密度回归。

**[光系粒子无表分配生成测试](docs/overhaul/2026-12-23-particle-packed/README.md)**：两套 VM 的单线程生成/解码对照、实机线程与存档回归。

**[T-Engine 云端现代化与 Linux 构建](docs/overhaul/t-engine-modernization.md)**：独立构建、离线实机回归、LuaJIT 2.1 候选与后续路线。

## 获取两套源码

仓库保留 [原版 1.7.6 源码包的目录结构](original/t-engine4-src-1.7.6/)、[展开的原版 Lua 对照](original/lua-1.7.6/) 和 [Overhaul 开发版](overhaul/)。请保留它们在仓库中的相对路径，构建、测试和 AI 工具会使用这些目录。日常改动放在 `overhaul/`。

三个较大的原版资源包通过 Git LFS 保存。首次克隆前安装 Git LFS，在 PowerShell 中运行以下命令。已克隆的仓库可以直接在根目录运行 `git lfs pull`。

```powershell
git lfs install
git clone https://github.com/trabotrapego-bit/tome4customize.git
Set-Location tome4customize
git lfs pull
git lfs fsck
```

本机存档、过往实玩回放、每日工作日志和构建缓存未纳入仓库。使用源码和素材前请阅读 [代码许可](overhaul/COPYING)、[素材说明](overhaul/COPYING-MEDIA) 与 [原版来源和许可记录](ToME4-1.7.6-notes.md)。

## 项目导览

**[粒子与混战性能研究](docs/overhaul/2026-12-23-particle-performance/README.md)** 汇总了脚本缓存前后对照、32～400 名首领混战、粒子工作线程采样和四项优化建议。克隆仓库后可用浏览器打开 [交互式报告](docs/overhaul/2026-12-23-randboss-battle-profile/index.html)，按回合查看耗时分布。[混战测试方法](overhaul/benchmarks/randboss/README.md)与 [AI 高速运行实测](overhaul/ai/PERFORMANCE.md)也已收录。

原版实玩可双击 [Watch-Vanilla.cmd](Watch-Vanilla.cmd) 查看本机只读面板。详见[原版战局观察、回放与数值记录](docs/vanilla/README.md)。它独立于改版程序，启动面板不会启动游戏。

开发前可先读 [1.7.6 原版系统与 Overhaul 开发导读](docs/systems/README.md)。其中整理了角色属性、职业、天赋、装备和战斗结算的调用关系，并提供[数值算例](docs/systems/05-examples.md)、[职业速查](docs/systems/06-classes.md)和[天赋树反查](docs/systems/07-tree-index.md)。

当前开发版本使用 **poe2-v2** 战斗规则。参阅[独立异常系统与跨阶](docs/overhaul/ailments-v2.md)、[战斗与单位面板](docs/overhaul/combat.md)和[测试报告](docs/overhaul/validation-v2.md)。鼠标悬停看简报，瞄准时按当前技能估算，`C` 查看自己，`Shift+C` 查看可见目标。单位提示用金色横条显示震慑累积，其他控制累积用[带进度边框的图标](docs/overhaul/screens/tips/ailments.png)显示。

**[悬浮窗操作与实机图](docs/overhaul/tooltips.md)**　悬停查看摘要，按住 `Alt` 展开，松开收起。按住时换目标仍显示详情。滚轮移动三行，`PgUp` / `PgDn` 翻页。按住 `Ctrl` 看装备主要差值，按住 `Ctrl + Alt` 看全部对比。地图和背包沿用 `Shift+L` 锁定。瞄准时可按住 Alt 左键确认，右键取消。

在项目根目录双击 **[Play-Overhaul.cmd](Play-Overhaul.cmd)** 即可运行基于 ToME4 1.7.6 的 Overhaul。启动器为当前进程设置 DLL 搜索路径，并用 `--home` 指定独立存档目录。直接运行裸 exe 会绕过这两项设置。

| 操作 | 入口 | 用途 |
| --- | --- | --- |
| 日常游玩和调试 | [Play-Overhaul.cmd](Play-Overhaul.cmd) | 打开主菜单，初始窗口为 1280×800。首次启动有原版联网选项，想保持离线可选 **Disable all online features** 并确认 |
| 编译原生代码 | [Build-Overhaul.cmd](Build-Overhaul.cmd) | 编译或增量更新 `overhaul/bin/Debug/t-engine.exe`，重建前请关闭正在运行的开发版 |
| 回归测试 | [Test-Overhaul.cmd](Test-Overhaul.cmd) | 编译、检查预览表和异常规则、建角、面板按键、移动与存读档、五职业战斗与截图。每次使用新目录 |
| 原版一致性检查 | `py.exe -3.13 -B tools/windows/verify.py` | 在项目根目录执行。按 SHA-256 比对原版及其内层包，列出差异到 `.win/verify.json`，忽略生成的 `overhaul/bin/`。以后主动改版产生差异时会返回非零 |

原版和一期档案分别保留在 `.win/play/home/` 和 `.win/play-poe2-v1/home/`。新规则只读取带对应标记的档案，不会迁移或清理旧档。

## 日常开发

- 游戏逻辑、内容定义与引擎 Lua 分别在 `overhaul/game/modules/tome/class/`、`overhaul/game/modules/tome/data/` 和 `overhaul/game/engines/default/engine/`。修改后重启游戏即可。涉及新角色数据或存档结构的改动应用新档测试。
- 修改 `overhaul/src/` 下的 C、C++ 或 `overhaul/bootstrap/boot.lua` 后，先执行构建入口。LuaJIT 的生成文件和编译中间文件放在 `.win/build-x64/`。
- 粒子脚本首次使用时按资源路径缓存字节码。切换楼层保留缓存，存档只保留特效数据。开发时修改 `data/gfx/particles/inferno.lua` 后，在游戏控制台执行 `require("engine.Particles"):clearScriptCache("inferno")`，下一次创建该特效就会读取新脚本。省略参数可清空所有粒子脚本缓存。正在播放的实例继续使用原来的定义。
- 日常角色存档位于 `.win/play-poe2-v2/home/T-Engine/4.0/tome/save/`。配置在同级用户目录的 `settings/`，最近一次运行日志为 `.win/play-poe2-v2/te4_log.txt`。备份时保留整个 `.win/play-poe2-v2/home/`，其中还有世界存档、解锁信息与键位。**请勿把整个 `.win/` 当成编译缓存清除。**
- 测试运行记录放在 `.win/tests/<日期和时间>/` 下的 `new-game.log`、`reload.log` 和 `result.json`。测试需要可交互的 Windows 桌面。脚本仅向自己启动的窗口发送消息。测试期间让窗口保持原分辨率，避免操作它。
- 遵循 [项目约定](AGENTS.md) 记录工作，保持 `original/` 只读。

## 如何重建

本机已验证 Windows 11 x64、Python 3.13、系统自带的 curl 和支持 Zstandard 的 tar。图形运行需要 OpenGL 驱动。项目目录下的工具链已就绪，无需另装全局 MSYS2 或更改系统 PATH。

首次在另一台符合条件的开发机上构建时，运行 `Build-Overhaul.cmd` 会按 [依赖清单](tools/windows/msys2-lock.json) 拉取并校验 60 个 MSYS2 UCRT64 包，约 139 MB。缓存位于 `.win/cache/`，工具链位于 `.win/ucrt64/`。如需重新展开依赖，可执行 `py.exe -3.13 -B tools/windows/setup.py`。若上游清理了旧包，可复用已校验的缓存。

上游的 [Windows 编译讨论](https://forums.te4.org/viewtopic.php?p=229734) 和 [编译指南](https://te4.org/wiki/How_to_compile) 使用 Premake 和 MinGW。当前脚本依据本地 [te4core.lua](overhaul/build/te4core.lua) 生成 Ninja 构建文件，使用 [MSYS2 UCRT64 环境](https://www.msys2.org/docs/environments/)、GCC 16.2、Ninja 1.13.2、SDL2 兼容库、SDL2_image、SDL2_ttf、OpenAL Soft、Vorbis 和 libpng。使用源码自带的 LuaJIT 2.0.2 与 PhysFS，核心版本 17。附带调试符号，未启用 Steam、Discord 或内嵌浏览器。

## 测试覆盖与已知情况

回归脚本从 `-Mtome` 进入独立测试环境，使用建角接口创建普通难度、冒险模式的 Cornac 狂战士。它用原生选项 `-Eno_birth_popup=true` 略过初始加点和开场弹窗，检查非作弊标志、角色与世界存档 CRC，并比较重启前后的地图、层数、位置、生命、等级和回合计数。测试还验证引擎的 Shift+C 目标查看、Windows 窗口 C 键和 Tab、异常进度和跨阶回合的保存与恢复，并检查无标记和一期档案副本的隔离。

[五职业回归](tools/windows/combat_matrix.py) 为每个职业输出至少 38 张实机图。脚本核对其中 31 张基础截图的尺寸，游戏内另测附着与状态分栏、瞄准预测、按住 Alt 换目标及装备对比。设置环境变量 `TOME_MOUSE_BIRTH=1` 可改用基于坐标的鼠标建角，后台窗口或分辨率变化会影响这条可选路径。角色创建界面改动后可能需要更新[测试脚本](tools/windows/smoke.py)的控件位置。

- 当前源包是官网的无音乐版，日志会提示缺少背景音乐。其余音效保留。
- 退出游戏时，原版 `SavefilePipe:forceWait()` 会等保存协程结束，随后引擎可能又尝试恢复它，日志显示 `cannot resume dead coroutine`。本次测试在保存校验完成后观察到该提示，进程正常退出，重启读档及继续游玩均成功。自动测试会把这种退出提示写入报告，其他协程错误仍会导致测试失败。
- 旧版原生代码在现代 GCC 下有类型转换等警告。兼容设置放在 [构建脚本](tools/windows/build.py) 中。当前验证范围是本地基础游戏，不包括在线功能、付费 DLC 和完整通关。
