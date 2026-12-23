# Windows 粒子实例化适配（v12）

## 问题及改动

1. v11 的实例化绘制已使用项目内 GLEW 的 Windows 调用约定与函数指针，但原 SDL 初始化未明确请求支持 GL 3.3 的 compatibility profile；在只提供默认 GL 2.1 的 Windows/WGL 驱动上会直接关闭优化。此次 Windows 优先请求 GL 3.3 compatibility，创建/绑定失败时回到原 2.1 请求。安全模式保持旧请求；另外保留 `TE4_GL_CONTEXT=legacy` 显式旧上下文。实验中切换 `TE4_PARTICLE_DRAW=legacy` 不改变上下文请求，否则无法公平比较两种绘制方式。
2. 实例化绘制校验全部实际使用的 core GL 函数指针，并用 core `glUseProgram` 替换原来依赖较早 ARB 扩展别名的调用。初始化增加一次禁止光栅化的单实例 quad 驱动探针；恢复 GL program、VAO、VBO 和 rasterizer-discard 状态。缺少入口、兼容 profile、着色器或驱动探针失败时关闭优化并打印原因，旧绘制路径保持原样。普通粒子、特殊粒子、游戏随机数路径未改变。
3. `Play-Overhaul.cmd` 每次启动前使用已存在的增量 Ninja 构建流程，避免修改源码后仍然运行旧 exe。明确设置 `TOME_SKIP_BUILD=1` 才允许直接启动已有预编译文件。
4. `run_fixture.py` 支持 Windows 原生 exe 和实际 GPU，不强制 Linux offscreen/llvmpipe；添加本地 UCRT64 DLL 路径，正确捕获 Windows `te4_log.txt`，使用有效 .exe 后缀与 `.win/tests`，原样校验 Linux/Windows 源存档并仅转换**克隆**下的操作系统存档目录。新增 `--require-instancing`，实例化未真实绘制任何批次时立即报告失败。

## 已验证与未验证

- 使用 Debian x86_64-w64-mingw32 GCC 14-posix，采用项目 lock 文件中的原生 Windows SDL2-compat 2.32.76、SDL2-image 2.8.12、SDL2-ttf 2.24.0 等头文件（下载 SHA-256 已校验），按 Windows build.py 的核心预定义和 include 路径编译 `main.c`、`particles.c`、`glew.c` 为 x86-64 PE/COFF 目标文件，成功。链接合并三个目标文件后所有 GLEW/WGLEW 动态入口符号已解析；日志为 [windows-cross-build.log](data/windows-cross-build.log)。旧代码指针类型宽度等警告仍在，本轮不扩大改动。
- Python `tools/windows/test_render_fixture_paths.py` 测试两种目录方向的 fixture 迁移、源清单键与哈希保持和设置路径均通过。Python runner 语法和 CLI 检查通过。
- Windows 本机当前离线，因此完整 Windows UCRT64/Ninja exe 链接、RTX 5080 实际 OpenGL shader/像素读回、实际批次计数和性能仍需在用户机器验证；这里的 COFF 交叉编译是 ABI/源码验证。

## Windows 验收步骤

用固定 400 Boss fixture 的 home 目录作为参数，避免重新生成不一致的场景，并关闭其他运行中的游戏窗口。

```bat
Test-Overhaul-Render.cmd --fixture "K:\path\to\fixed-fixture\home"
```

此脚本先运行独立 GL 像素读回（8 种混合/旋转组合，最大通道误差不超过 1），再进行同一 fixture 的旧绘制→实例化完整 120 tick 对照。若实例化不可用或实际绘制批次为 0，立即失败并显示日志路径；任何 tick 摘要/RNG 分叉也会报错，不使用后续结果比较性能。两项均写入 `.win/tests/randboss-fixture-*`，保留各次日志及 `comparison.json`。

也可单独在同一窗口内运行（首轮诊断 12 tick）：

```bat
Build-Overhaul.cmd
py -3.13 overhaul\benchmarks\randboss\run_fixture.py --fixture "K:\path\to\fixed-fixture\home" --ticks 12 --densities 100 --render-modes legacy particle --require-instancing --trace-every-step --visual-check
```

检查日志中的 OpenGL context version/renderer、`Particle drawing: instanced compatibility-profile eligible batches enabled` 和 `PARTICLE_INSTANCE_STATS`（首项 true、批次/绘制次数大于零）。旧模式需首项 false。全场 120 tick 的数据、轨迹及相同显卡实际渲染时间另行记录。
