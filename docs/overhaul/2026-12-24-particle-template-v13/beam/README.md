# v13 Beam / Breath / Lightning 共享几何与 packed generator

## 源码范围与实现

42个模板，含现有 38 个 tome 基础 beam/breath/lightning 变体（ball_lightning 由 radial 专项另行优化，未重复覆盖），新增 light_cone、boot 三个同构模板、DLC psionicbeam；实际列表见 beam-files.txt。40个模板使用已存在的 generator_packed_v1 ABI，另两个 storm_lightning/farportal_lightning 使用同构 fork 几何缓存、保留特殊 named 回调。gravity_breath 的普通 fallback 使用 packed，原来仅发射一个粒子的高级 shader 分支保持原样。

- ParticleBeamGeometry.lua：每个 Lua VM 独立 128 槽直接映射缓存，精确比较 tx、ty、tile_w、tile_h 四个数值参数；保留正负零。一次计算原始 math.ceil/sqrt/atan2、方向 sin/cos，按需计算原始正负90度向量，16个同构直线 beam（包含 boot/DLC）共享。七个离散整数角度 -3..3 的 math.rad/sin/cos 结果独立共享，每粒仍抽原 RNG，连续角度不量化。共享记录只返回标量，不缓存 Actor、随机序列、粒子实例、动画帧或最终像素。
- Breath/fire/cold/dark/blood/earth/light/acid/time/slime/temporal/light_cone：每个 emitter 仅计算一次 sradius、方向上下界；nb 每次 emit 后更新速度上下界及 size，历史 unused rng.percent(40) 等抽样不删除。保留有符号零坐标的原 0*cos/sin 表达式。
- Lightning line：已完成的固定点序列由首元素 table.remove O(n) 逐次移动改为 O(1) 游标、释放已消费点；预计算真实原始基向量、侧向量及段长。保持原 trail 编号，包括 shadow_beam 的动态 last_id。
- Lightning fork：固定一条 fork 存储其原始 cos/sin；窄角离散查表只用于 rng.range(-3,3)，动态重新生成的 storm/farportal 每次更新重新构建各 fork。连续随机仍独立。
- 原来定义时未使用的随机 breakdir、每粒随机颜色/alpha、原有发射顺序与更新、纹理、blend、system_rotation、trail 均保留。旧 native 支持 named generator，新的 packed/native decoder 按 ABI 读29个字段。

## 专项验收

基于项目实际 CMake/Ninja Linux 构建的 LuaJIT 2.0.2 和引擎 SFMT 对象，直接编译原生产 particle_generator.h 中的 named/packed 解码函数。每个模板3种参数（32×32、48×48、64×48，方向与半径变化、static/widebeam/高级shader分支）、2种密度（25%、100%）、2个种子（50127/50128；后者预热同一精确 ray key，验证跨家族缓存复用）。每次重新初始化 Lua VM 和 RNG，运行90次原始 update(self)，用原 native 同样的密度与空闲槽编号发射规则调用生产 decoder。分别比较原旧 named、新 named、新 packed。每个事件记录槽编号、调用成功状态、全部解码粒子结构体字节；比较后继 SFMT 随机字、max 数量、texture、blend/engine、rotation/rotationv、持续标志。

最终504对照案例，328,441次生成事件逐字节相同，0错误，后继 RNG 均匹配。分组原始 CSV 见 results.csv（case编号、密度、种子编号、packed使用、事件数、错误数、最大粒子、后继RNG、旧/新耗时）。隔离测试旧合计1.192s、新0.826s（约−30.7%），包含重新初始化、更新与生成，不包含真实渲染；并非整场游戏性能结论。高级shader分支保持原始逻辑，物理显示像素/完整线程调度由项目集成验收负责。

## 复现

需要已经构建好的 v12 或 v13 Linux 原生 checkout，其中包含 .linux/build/build.ninja、libte4-runtime.a 和 SFMT.c.o（或指定 build-dir）。执行：

    python3 build.py /path/to/built-checkout
    ./run.sh /path/to/v12-source /path/to/v13-source

如需指定原生构建目录，增加 --build-dir；输出默认 results-rerun.csv。run.sh 必须从指定新源码根目录执行实际程序，因为独立 harness 将 VFS helper 路径 /engine/ParticleBeamGeometry.lua 映射为本地项目文件；实际游戏的 worker 则使用原有 VFS 机制加载。每个文件任一行为不等价，程序以非零退出码停止并显示首个错误。无额外素材或文件网络依赖。

## 补充覆盖（独立增量）

补上两个实际同构而名称不同的模板：mudflow（普通 breath，固定 RGB 仍保留原随机采样）与 sun_path（house_flamebeam 同构，独立持续相位及原来颜色/alpha）。统一在 ParticleBeamGeometry.lua 内加入 32 槽精确 radius/tile_w/tile_h key 的不可变 0..12 阶段计算闭包；所有当前 breath/temporal/light_cone/mudflow/fallback gravity，包括 boot 的同名模板，更新时直接取得同原始表达式得到的 velocity_min/velocity_max/size。house 与 sun 的离散整数周期 0..362（正常循环0..359，初始阶段可到361/362）按需共享原 cos(rad(i))，连续或异常相位仍执行原表达式。

重新验证16个实际改变的文件、192个案例、160,428生成事件，逐字节、后继 RNG 一致，0错误；另对新 mudflow、sun_path 的热缓存显式校验同一 closure 复用、13阶段和363个整数相位结果与原表达式完全相同。extra-results.csv 是增量原始数据；results-final.csv 合并未改候选与增量测试的数据（最新44模板×12=528案例，零错误），不混同重复运行。beam-files.txt 与 harness 已更新到最终44模板清单。
