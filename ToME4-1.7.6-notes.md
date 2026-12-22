# ToME4 1.7.6 二次开发与许可核对

核对日期为 2026 年 12 月 16 日。范围是官网发布的基础游戏与 T-Engine4，未审查付费 DLC、第三方模组或开发分支。

**本项目已选定路线 B，直接改造原版游戏本体。** 开发副本在 `overhaul/`，原版参考在 `original/`。具体目录与工作记录约定见 [AGENTS.md](AGENTS.md)。以下保留其他开发路线的调研结果供比较。

## 源码从哪里取

[官网下载页](https://te4.org/download)首列版本为 1.7.6。本次读取了 [Source / no-music 压缩包](https://te4.org/dl/t-engine/t-engine4-src-1.7.6-nomusic.tar.bz2)。[官方 Wiki](https://te4.org/wiki/Source_Setup)列出的 [Git 仓库](https://git.net-core.org/tome/t-engine4)在本次匿名访问时要求登录。

本次下载共 355,293,835 字节，实测 SHA-256 为 `e88084a4da4dc2ef1576f01b721ee57ab7643f4e7324072fe887c9c45bde0871`。可用它对比两份下载是否相同。该值由本次下载计算，未经官方签名验证。

## 先按交付目标选路线

| 目标 | 开发起点 | 交付范围 |
| --- | --- | --- |
| 调整原版界面、职业、天赋、物品、区域 | 在 `game/addons/tome-customize/` 写 Lua 插件，用官方客户端测试 | 发布自己的 `.teaa`，让玩家使用本机安装的原版资源 |
| **本项目采用的原版 Overhaul** | 直接在 `overhaul/game/modules/tome/` 修改游戏逻辑和数据，必要时修改引擎 | 可以先发布源码补丁。分发改版程序时按 GPL 提供相应源码，单独确认素材分发权 |
| 开发独立游戏 | 以 `game/modules/example/` 为起点，在新目录中设置模块名、入口和启动菜单 | 使用自己的名称、剧情、美术、音效和音乐，或取得相应授权。复用的 GPL 代码按其许可发布 |
| 给官方引擎提交补丁 | 先看包根目录的 `CONTRIBUTING` | 作者要求贡献者转让版权或授予重新许可权，允许约定仅重许可为开源许可。自行维护分支、编写插件无须仅为此转让版权 |

参考 [插件指南](https://te4.org/wiki/Addons)、[模块入门](https://te4.org/wiki/Getting_Started)、[独立发布指南](https://te4.org/wiki/Creating_a_standalone_release)和[作者的贡献说明](https://forums.te4.org/viewtopic.php?t=21351)。Wiki 部分例子来自旧版本，以下路径以 1.7.6 源码包为准。

## 源码和许可的对应关系

| 文件或目录 | 实际核对结果 |
| --- | --- |
| 根目录的 `COPYING` 与 `src/main.c` | 包含 GPLv3 全文。C 入口文件声明 GPL 第 3 版或后续版本 |
| `game/engines/te4-1.7.6.teae` | 包内的 `engine/Module.lua` 负责模块和插件加载，带有 GPL-3.0-or-later 声明 |
| `game/modules/tome-1.7.6.team` | 包内的 `mod/init.lua`、`mod/load.lua`、`mod/class/Game.lua` 等带有相同声明。可用 ZIP 工具查看副本 |
| `COPYING-MEDIA` 与[官方许可页](https://te4.org/license) | 包内说明明确限制 `/data/gfx` 的媒体。官网将限制写到所有图形、音频和音乐，仅限配合 Tales of Maj’Eyal 使用。独立游戏需替换或另获授权。包中给出的授权联系人为 `darkgod@te4.org` |
| `game/thirdparty/licenses/` 和引擎包内的 `data/font/` | 库和字体附带各自的许可说明。按实际分发清单核查，保存所需声明 |

在主模块的 1,782 个 Lua 文件中，有 1,757 个在前 1,800 字节内同时包含 GNU GPL、版本 3 和允许后续版本的常见措辞。其余 25 个没有匹配这组措辞，包括部分语言、声音配置及游戏数据文件。此统计只用于定位要复核的文件，不能据此认定它们没有授权。主模块还含有 201 个 OGG 音频文件，打包独立游戏时不能把无音乐版整体当成纯代码使用。[官方 DLC](https://te4.org/tome/dlc)和第三方插件也要按各自授权核查。

## 单独验证插件的可选步骤

1. 在测试安装的 `game/addons/tome-customize/` 中放入 `init.lua` 和 `hooks/load.lua`。在前者中设置 `short_name = "customize"`、`for_module = "tome"`、`version = {1,7,6}` 和 `hooks = true`，按[插件示例](https://te4.org/wiki/Addons)补齐名称、作者等元数据。
2. 先做一个可见的小改动。可在 `hooks/load.lua` 绑定 `Actor:tooltip`，通过 `data.ts` 追加一行提示。触发位置在主模块 `mod/class/Actor.lua` 第 2133 行。用新建测试角色分别验证启用、存读档和禁用后的表现。
3. 新增天赋、职业时启用 `data = true`，将自己的定义放在 `data/talents/` 和 `data/birth/`。在 [`ToME:load` 钩子](https://te4.org/wiki/Hooks)中先加载天赋，再加载职业。主模块 `mod/load.lua` 第 174、239、267 行分别是原版天赋加载、角色创建定义加载和钩子触发点。
4. 原有钩子无法满足需求时再用 `superload` 扩展具体函数，尽量少用 `overload` 替换整份文件。开发时直接加载目录，发布时把目录内的文件压成 ZIP 并改名为 `tome-customize.teaa`，保证 `init.lua` 位于压缩包根目录。

## 对外发布前

- **仅自己使用且未向外提供副本时**，GPL 不要求把改动公开到网上。
- **分发改版可以免费或收费**。保留原版权、许可和免责说明，随附许可全文，显著写明修改及日期。受 GPL 约束的衍生程序整体按适用的 GPL 发布，不能禁止接收者依法修改或再分发。
- **网上分发编译版时**，最直接的方式是在同一下载页向接收者免费提供该版本完整对应源码及所需构建、安装脚本。只给原版仓库链接无法覆盖自己的改动。
- **插件复制或修改原版 GPL 代码时**，应遵守其许可。对于与原版紧密结合的插件，建议按 GPLv3 发布可编辑的 Lua 源码。仅凭单独打包无法判定插件可以闭源。
- **单独建立素材清单**。公开条款未明确界定哪些改版仍算原游戏，也未明确授权随改版整包再分发原画或音频。可先仅交付插件，或就具体用途取得书面授权。

以上依据 [GPLv3 第 1、2、4、5、6、10 条](https://opensource.org/license/gpl-3.0)和[ToME4 官方许可](https://te4.org/license)整理，供技术选型和发布准备使用。
