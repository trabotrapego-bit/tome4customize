# v13 同构粒子中间动画缓存

## 实际复用层

本轮保留原每发射器的随机状态、时间相位、原贴图和颜色混合。缓存的是原 GL shader 内与颜色无关的 **RGBA32F 调色板坐标/透明模式**，不是游戏背景、混合后画面或固定的动画录像。

- shockwave2：ball_fire、ball_frostfire、ball_blight、ball_darkness、ball_physical 五种元素环爆炸原本使用同源 shader 和不同纹理。缓存 GetFireRingColor 所用 palette UV、原始 phase fade 和有效区域标志。显示时仍从各自纹理采样，再按原顺序乘 fade 和实际顶点 alpha。
- fireball.frag：fireflash/fireball 两个 Lua shader 定义真正共享源码；flame、fireflash、iceflash、bone_explosion、corpse_explosion、pustulent_fulmination，以及 bolt_fire/firetrail 等对应不同原纹理、寿命或参数。缓存 GetFireBallColor 的昂贵五/十次 simplex noise 后 UV 和中心 alpha 强制为1的模式；爆炸核心、射线、裂纹、碎屑、外球壳、纹理颜色和 Uberblend 仍由原 shader 每次计算，不合并这些依赖原 RGBA 纹理的部分。
- 现有 v12 linked-program/material 缓存扩展到 shockwave2、fireflash/fireball 同一源程序；spinningwinds/spinningwinds2 和 flames/sparks；全部13种 volumetric 别名（源码直接核对都使用相同12个静态 uniform 和独立 tick_start）；另外 stone、lightningshield、circular_flames、flamehands、flamewings、awesomeaura、crystalineaura、shadow_simulacrum、sunaura 等同源静态参数粒子 shader 家族加入可选材质缓存。保留每种 shader 定义各自默认值。water/poison_water/ocean 等 sampler/使用位置不同，未合并。共享 program 不减少每帧 fragment 运算，本轮真正的片元运算复用来自中间坐标缓存。
- 独立实验开关 TE4_PARTICLE_COORD_CACHE=1，进程启动时启用后仅编译 shockwave2/fireball 的中间 cache 路径；默认关闭时预处理后的 GLSL 主体与 v12 逐行等价（已脚本对照）。旧材质缓存仍通过 TE4_SHADER_MATERIAL_CACHE=1 独立启用。可单独使用两项，不改变普通粒子实例化/地面裁剪开关。

## 安全边界

实际 GL3.0/float FBO、普通单 quad、原始 UV、无旋转/倾斜的正交变换、完整落入 viewport、非MSAA、无用户裁剪面或线框模式，且精确 effective shader uniform 值和实际像素格局相同才走复用。缓存 key 含 shader program、全量相关 float 时间和形状参数（不取整、不量化年龄）、像素相对位置、viewport 大小及比例；不同颜色或纹理可共用，独立 phase 不会被强制同步。所有未满足条件的路径原样绘制。

第一次遇到 key 只登记，第二次精确重复才生成中间 FBO，之后共享，最多8个512×512 RGBA32F tile（纹理最多32 MiB）；LRU 替换。每次实际重用仍按原粒子顺序提交 final draw，不重排透明混合。缓存生成保存恢复 framebuffer/viewport/texture unit和完整 GL attributes、fragment color clamp；使用者继续原 shader 和 source texture。失败槽不重试直到淘汰；上下文销毁前释放资源。该设计保持高精度但不同 GPU 的光栅插值可能有极少 1/255 舍入差，因此当前默认关闭，Windows/RTX实际性能验证后决定默认值。

## 验收结果

Linux 云端真实 OpenGL，以生产 particles_draw 和 FBO 原始 RGBA8 读回作 A/B，不跑整场：

- v12 已有 healing/tentacles/rotatingshield 材质缓存重验：30组逐RGBA完全相同，3 program/6 material，15次切换+15次复用。
- shockwave2 5纹理、3相位，fireflash 5纹理、3相位，fireball 2纹理持续投射，共70组实际生产 draw。每组256×192 RGBA读回，累计3,440,640像素中25处差异，最大通道1/255、总差36，70组皆有可见效果，0 GL error。实际21次浮点中间FBO生成和28次缓存命中，证明跨纹理/透明度/整数位置复用有效；随机状态逐字节不变。合计21个首次key、21次生成、28次命中，在此专项模型上重用避免28/70次昂贵 noise 内层计算，但增加21个cache pass；不是墙钟提速结论，实战需测命中率与净成本。
- 17种同源程序别名 ×2交错比较共34组（spinningwinds/2、flames/sparks、13种 volumetric），所有RGBA完全相同。3 program/17 material，另外校验 program_use 显式绑定和 useShader 输出相同，gameplay RNG 不变。
- 追加的单源静态材质家族代码已审计/default values保留，未逐一像素覆盖。原生 Linux C 对象编译/整机链接/游戏实机启动均通过，现有告警仍是旧代码。Windows x86-64 交叉编译：重新取得 Debian MinGW GCC14-posix 和项目 Windows lock 中 SHA-256 校验的 SDL2-compat/image/ttf 等头文件，最终集成 v13 shaders.c、particles.c（含根的 generator-control 开关）、glew.c 均编译为 x86-64 PE/COFF 对象，合并后 GLEW/WGLEW 动态入口符号全部解析（data/windows-cross.log）。原生 Windows 完整链接与 RTX 实际视觉、性能仍待本机验证。

原始数据 data/real-gl-check.log、data/results.tsv、data/linux-build.log。另已对照关闭编译守卫后的 shockwave2.frag/fireball.frag，剔除空白后的代码与 v12 完全相同。

重复专项（Linux/Windows 正常构建后）：

    python overhaul/benchmarks/randboss/run_particle_coord_checks.py

该脚本临时复制已编译游戏、追加测试 Lua，使用独立角色 profile，并在进程启动启用坐标 shader；专项内部交替 cache off/on。正式固定存档性能 A/B 应独立关闭/开启 TE4_PARTICLE_COORD_CACHE，不在计时中加入像素读回。
