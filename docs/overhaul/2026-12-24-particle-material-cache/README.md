# 粒子同构渲染资源与材质缓存

## 资产与现状

扫描完整 Overhaul 的 graphics/particles_images 目录：376 张，PNG 共约 25.6 MiB、解码 RGBA 共 268.3 MiB。4 组完全相同 RGBA、5 张重复，理论纹理内存 6.00 MiB；实际是否同时驻留和使用另计。34 组 Alpha 逐像素相同、78 张同掩码变体（潜在 67.66 MiB），不能直接据此合并。例如 distortion 贴图的 RGB 是折射方向，tentacles 的右半纹理 R 通道参与位移，换色会改变几何；透明边缘RGB也影响插值。Heal、火/冰等同 Alpha 的多色贴图经对照不是单一 RGB 倍率的无损变换。

runicshield_purple/teal/yellow 三张 512×512 贴图的所有 RGB texel 分别固定为 (87,27,127)、(53,136,142)、(225,203,63)，Alpha 完全相同，单张 1 MiB，若三张同时驻留则可用一次 alpha 采样 + per-material 常量 RGB（在原 shader 上色之前恢复采样颜色）省 2 MiB。runicshield.png/dark/stonewarden 具有两种 RGB 值，不能混入该三张。当前不修改这些纹理，以避免对 addon 替换资源或 GL 驱动插值差异造成画质影响。这是下一轮小型贴图专项。

普通粒子已按贴图名字共享 GL texture，按粒子定义名字共享 Lua 编译 chunk，随机生成和更新是每发射器独立。不能把 RNG 生成结果统一缓存给所有发射器，否则轨迹与纹理动画节奏会锁步；更不能缓存最终混合画面给背景、透明度或深度不同的发射器。

## 实现：共享 GL shader program 与独立 material/phase

针对 healing、tentacles、rotatingshield 三种有实际同源多参数调用的粒子特效。旧 Lua shader cache 已共享 fragment/vertex shader 的编译结果，但按全部参数（颜色、形状、时间系数、前/后层等）分别 link GL program。因此同一 shader 源文件的变体仍有重复链接和 program 对象。

新实验路径把程序与材质分离：每个 shader + sampler layout 建立一个共享 GL program；每组完整参数有独立材质原型，所有静态 uniform（包括颜色、透明度、形状、采样单元等）保留。每次发射器单独 clone 其材质原型，保留自己的 tick_start 等 per-instance reset。Native 的 useShader 和 program_use 两条路径均设置 material；每切换材质时提交全部静态 uniform；连续使用同材质时跳过静态重复提交，仍更新每次绘制的全局 tick 和独立动画起点。局部 scalar/vector override 单独存储，覆盖后失效共享缓存，避免污染下一发射器。原像素 Shader、源贴图、混合、排序和视觉 RNG 不动。原型缓存4分钟到期且最多256变体，活跃 clone 持有原型及共享 program 的 Lua parent 引用。所有其他 shader 走原路径；可选共享路径暂不支持第三方自定义 uniform 数组覆盖。

默认关闭，实验启用 TE4_SHADER_MATERIAL_CACHE=1。将其置零、去掉环境变量或不具备新 native API 时直接使用既有独立 shader 路径。禁止将 GL program 复用宣称为减少每帧 fragment 运算；shader 的真实片元计算、取样次数和 draw 次数仍然保持。下一轮若需要深层动画像素复用，需同一 phase、纹理、形状参数、UV、相机和混合语义，先构建可验证的中间几何遮罩/颜色权重，而非缓存背景合成图。像 healing 使用多个颜色和 alpha 的组合，不能简单对最终图乘一个色值。

## 实测

- 来源：现有固定400 Boss日志的一次完整运行加载 12 个 healing program、12 个 rotatingshield、6 个 tentacles 变体。若三组全部走新路径，链接数量上限 30→3（少27次/90%），但未在本专项重复整场测试；实际显卡驱动 program 内存节省和 wall-clock 性能需实测。
- Linux 云端实际 OpenGL/FBO 的 useShader 路径，3个 shader 家族，每组两种材质、每种不同 tick_start，交叉顺序真实绘制并读回RGBA。30组×65,536字节 = 1,966,080 字节完全一致；每组的不同材质和不同 phase 输出均实际可区分。3个共享 program、6个材质，15次材质切换、15次同材质复用；gameplay RNG 状态原样不变。日志 data/real-gl-check.log。此项只验证像素、状态和路径，无计时性能宣称。program_use 同样应用 material/reset，但本轮未单独跑该绑定方式的像素检查；生产粒子使用 useShader。
- MinGW GCC 14-posix + 项目 lock 中校验的 Windows SDL2-compat 头文件，shaders.c 编译为 x86-64 PE/COFF 对象，与 bundled glew.c 对象合并，GLEW/WGLEW 符号全解析。日志 data/windows-cross.log；原生 RTX 5080 像素与性能仍待实际 Windows 机器验证。
- 资产分析：data/asset-audit.txt；可执行 python overhaul/benchmarks/randboss/audit_particle_palettes.py 重复。需 Pillow/Numpy，仅是离线资产分析工具；游戏运行不增加该依赖。

## 重复专项

Linux/Windows 编译项目后执行：

    python overhaul/benchmarks/randboss/run_shader_material_checks.py

专用临时角色/存档，测试本身会切换实验开关、构建同样的 shader 参数和 phase，FBO 原始读回比对，不跑400 Boss。Windows 使用用户正常的原生 exe 和 DLL 路径，日志在 .win/tests/shader-material-*/te4_log.txt。Linux 在 .linux/tests/shader-material-*/game.log。正式整场速度验收应在同一固定存档、密度和显卡、120 tick 计划下对比关闭/开启。

### 整合实战冒烟
最终 v12 集成 native Release 构建，显式开启 TE4_SHADER_MATERIAL_CACHE=1，原固定400Boss/100%粒子/540视野，12 tick。0–12 的完整状态及 gameplay RNG 摘要逐步与 r5 golden-prefix-104.json 相同，全部12显示帧 RNG 字节不变。实际 3 个共享 program、28个 material 变体（相对于每变体单独 link，避免25次 program link，89.3%）；1986 次材质切换、585 次同材质复用。真实粒子绘制批次3032。单组墙钟25.447s，不作为对比结论。因共享 program 可能增加 uniform 更新成本，仍默认关闭；深层动画遮罩缓存另行设计验证。
