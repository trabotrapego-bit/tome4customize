# v13：同构粒子族全源码优化

用户要求将源码可证明同类的效果一起改，不仅处理固定400 Boss局中恰好使用的技能。基础 v12 commit `3e60c0d783683d4a672f6005f3b8eccca009ec6b`。Original/main 保留。

## 覆盖

- 316 个 v12 主模块粒子定义的文本候选扫描（去除 RGBA 定义行、注释和空白）得到28组共95个。83个候选已经在 v13 中改造，另外12个（acid/dark、4 thrust、freeze/lightning_explosion、slime、3 teleport）本来就使用 C declarative native generator，没有每粒 Lua 回调，保持原样。候选清单 `data/v12-source-candidates.json`。
- 实际改造127个定义，其中123个主模块、3个 boot 和1个 Possessors addon。三个独立批次分别43/40/44；不含新 helper 与 Shader 文件。还覆盖纹理/动态分支不同但 geometry 可证明相同的模板。
- **Bolt、trail、charge**：24个同族共用每VM的32槽精确模式+地图尺寸几何工厂；19个其他同族 packed/常量几何优化。《bolt/README.md》。
- **Ball/雾/燃烧**：40个同族使用共享圆盘/辐射几何、精确离散角 trig 缓存、128组 radius+divisor 不变速度曲线共享，保留每发射器自己的阶段/随机状态。高级 shader 路径保留。《radial/README.md》。
- **Beam/breath/lightning**：44个同族共用128槽精确 ray geometry（方向/距离/两侧向量及离散 jitter），32槽呼吸阶段曲线，整数相位 cos 查表；固定 fork 预计算、线形点消费从 table.remove O(n) 改为 O(1) 游标。所有原 RNG、图块尺寸、发射数量/纹理、blend、trail、方向保留。《beam/README.md》。
- **环状/flash 中间动画缓存**：另见 [Shader 专项](../2026-12-24-particle-coordinate-cache/README.md)。跨色纹理重用全精度 palette UV / fade，原纹理颜色/混合与独立相位保留。明确编译期开关、完整状态保守 fallback、32 MiB 上界，实验默认关闭。
- 新 native 生成器开关：`TE4_PARTICLE_GENERATOR=legacy` 选择现有兼容命名回调，默认自动使用 packed。独立 `TE4_PARTICLE_GENERATOR_STATS=1` 可诊断 packed/named/native 每批生成尝试数；正常运行关闭原子计数。此开关不改变画质和密度。

## 精确性与专项性能

- Bolt/trail：43种×3尺寸，10,000颗/路径，258次交错计时；真实 LuaJIT、SFMT 和生产 C decoder 全29字段位级与后继随机一致。旧命名路径4.412s→packed2.014s（−54.35%）；已有 bolt_light packed 另测49.04ms→39.28ms（−19.9%）。原始数据见 bolt。
- Radial：40种、450动态案例含10个高级路径；发射/元数据/29字段及SFMT snapshot 完全一致，128组缓存键、数值误差 1e−12 不合并、淘汰/旧引用仍有效专项通过。3次30k中值合计2.127s→0.929s（−56.3%），40变体均提升，原始 CSV。
- Beam：44×12=528案例（尺寸、参数、25/100%密度、两个种子，含缓存冷/热、90次动态update），350,237生成事件全字段字节和后继RNG一致，0错误。专项1.246s→0.873s（−29.9%），包含初始化/更新，不含画面。各家专项不同工作量，不直接平均成整场提升。
- Linux 真实生产 VFS、worker、排队、draw 路径专项：全部123个主模块变体实际初始化并生成活粒子；111个走自动 packed，12个高级 Shader/特殊线形路径仍走 named；游戏RNG在定义加载和 worker 运行中逐字节不变。包含未出现在压力存档的变体。4个 boot/addon 脚本由 native decoder 专项验证，不宣称实际 addon 活动地图实测。日志见 data/final-worker-smoke-123.log。25%粒子仅用于覆盖性 smoke（避免几十发射器同时加载造成渲染瓶颈），不是性能或画质基准。
- Shader 专项70组真实FBO画面，3,440,640像素仅25个差异最大1/255；额外17种同源shader别名34组RGBA完全相同，老3家族30组重验一致。21次FBO生成、28次命中。真实 RTX 驱动仍待验证。

## 固定战斗验证

原始400Boss fixture SHA256 仍为 4d8a4823cacc22a02711ba622f1f67b39b5d2765bb60ea31fa3e6f7da40d929c。新云端恢复 v12 原生 Release（相同 LuaJIT）后重放104步，历史r5 golden 0–70完全重现，71步状态摘要分叉而SFMT及实体数仍一致。故本轮采用当前机器 v12 的70步可重现前缀作质量门槛，保留历史104，不将不同轨迹作性能对照。实时基准数据见 `data/v12-reference-104.json` 和 `v12-current-golden-prefix-70.json`。本轮不改战斗 AI、地图、伤害或其他玩法。

- 默认 packed + 旧 Shader 路径：新机器同源 v12 前70步状态/RNG及实体计数逐步完全一致，70显示帧 SFMT 逐字节不变；19,634,716 packed生成尝试、979,949 named、541,998 native（Lua回调中95.25% packed）。70 tick 观察墙钟70.408s（逻辑21.569s、display48.566s）；前面 v12 104 tick与本轮其它专项并行，时长/渲染调度波动大，不能宣称全局提升。
- 两项实验 Shader 开启：实际15个 program/75种材质，8096材质切换、3851连续复用；19,558,943 packed、870,410 named、538,485 native。全部70显示帧SFMT不变。同 v12 0–37步完全一致；38步状态变、RNG/数量仍同，41步 RNG与数量也分叉。完整耗时67.598s仅作观测。中间UV缓存实战 194 拒，但专项存在28个实际命中；保留默认关闭，并补19种拒绝原因统计，用下一轮更强固定压力分析真实覆盖。未擅自放松浮点或像素几何门槛。
- 用户追加：制作所有可生成职业等量且每个 Boss 额外100万生命的400Boss固定场，避免随战斗推进怪物大量死亡、压力骤减；制作一次原始第0tick存档，v12/v13之间复用。新基准单列，不替换旧原始档或历史70/104轨迹。

## 均衡高生命新压力场
25个可生成职业各16个，400名50级Boss，初始和最大生命均原值+100万。第0tick同档保留，所有30 tick均400存活。v12/v13修正版墙钟68.166/67.139秒、逻辑30.426/29.020、display37.620/37.977，初始状态完全相同但第1tick分叉；v12自身重复也第1tick不等。新场首次捕获原有 Anomaly Meteor 的渲染回调执行真实战斗，已将其移回技能逻辑并修正来源，修正版30帧RNG检查全部通过。详细配置、两次轨迹、原失败证据见 [balanced](balanced/README.md)。
