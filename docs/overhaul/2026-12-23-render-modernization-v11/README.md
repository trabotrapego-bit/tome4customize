# v11 地面效果局部渲染与粒子实例化

用户指定只做两项，不新增双缓冲和线程改造。保留旧路径和视觉、游戏状态对照。v10 固定 fixture、400 Boss、540/540视野、100%粒子。Linux 云端软件 OpenGL；Windows/NVIDIA 尚未测试。

## 实现
- 地面效果：Map.displayEffects 按真实 seen_grids 键、整格+过滤余量构建边界，GL_REPEAT 边缘保守使用全轴；对已知 target_fbo Shader 的最终合成 quad 设置 scissor，保留完整蒙版、完整 clear、UV、Shader、混合、动画和遍历顺序。GL 矩阵和真实 viewport 投影，额外2px边界；保存恢复 scissor 状态，任何未知 shader/旧 native/已有 scissor/不安全 blend、深度、模板、颜色逻辑/掩码等状态回退。TE4_GROUND_EFFECT_CLIP=legacy 关闭，groundEffectStats 报告 pass/clipped/fallback/名义全幅和裁剪区域像素（并非真实硬件 fragment 次数）。
- 普通无 trail 粒子：保持原计算的左上坐标、大小、RGBA，worker 用28字节记录替代展开112字节顶点/UV/color；GL3.3兼容 profile，专用 VAO/VBO 和 GLSL，保持原模型/投影、混合、颜色夹紧、发射器顺序、250粒子反向块；shader、扭曲、trails/lines、旧 GL 回退，保持原数组用于混合拖尾/上下文回退，常规路径不重复写旧数组。无新线程/双缓冲；每发射器draw次数不变。TE4_PARTICLE_DRAW=legacy 关闭，fixtureInstanceStats 报告适用/实际批次/粒子/上传字节/GL draw数/旧路径批次/粒子。上下文销毁前清理新资源。
- 使用 run_fixture.py --render-modes legacy both ground particle --densities 100 --ticks 12 --trace-every-step --visual-check，独立 --render-checks 实际GL像素读回、--render-profile 诊断、--render-cpu 线程/进程CPU时钟。正式计时不加 readback。

## 第一台云环境已观察并记录的实际结果
- 真实 GL 地面18种场景（15裁剪/3回退）每种777216字节RGBA像素完全一致；名义 shader 合成像素 2764800→1116745（−59.6%），单格153600→10000（−93.49%）。覆盖边缘/滚动/缩放/动画/已有scissor。恢复的 test module 含第19种连续重叠特效与状态泄漏断言，待复验。
- 真实 GL 粒子冻结测试522活粒子，八种混合/旋转/缩放组合，CPU复原与 legacy 展开逐字节相同。98304像素中12处、15通道仅差1，最大1/255，绝对差总和15，无GL错误。实际第一完成绘制帧 56 instanced batches 5340粒子、上传149520B；379 legacy batches 5153粒子。首步战斗摘要/RNG同v10。
- 12逻辑步，四模式使用同一个native可执行文件和配置，0–12每步状态与RNG摘要均相同，末步239 Boss/298 actor/816 projectile/39 effects，12帧。地面开启的模式均209/209次局部裁剪，名义像素433382400→88142176 (−79.662%)。两项合开121357实例化粒子绘制/193658旧式绘制实例，上传3397996B，而同样实例的旧展开数据对应13591984B。
- 实际画质验证与战斗摘要验证彼此独立；视觉粒子生命周期随工作线程与渲染调度不同，实际绘制次数可不同，配置密度未改变。首轮max lag legacy/both均11帧，平均1.122/1.132帧；未见新增最大首绘延迟，不是全面同步验收。
- A组（legacy→both→ground→particle），以及B组反序前两次实测值见 data/observed-first-v11.tsv。原云环境重启导致未导出的原始日志和工作区丢失；表格由重启前工具输出恢复，而非原始日志。未观察到B组余两次结果，不编造。第一组逻辑墙钟波动很大，不以单轮负载变化推导普遍加速比例。恢复后实际使用同一前置v10补丁与两位开发者原始编辑脚本，另行重新编译验证。

## 下一步
恢复后先存档软件补丁、补跑19案例及短A/B。性能可信结论需固定同机器足量重复、完整120 tick验收、真实硬件测试。不要由软件渲染数字直接推断 RTX 5080 实测。

## 恢复后最终复验
从 v10 累积补丁恢复，两组件由原编辑脚本重新生成、独立组件 patch 及累积 checkpoint 均保存，Linux Release 编译成功。
- 完整19组 ground 测试均RGBA逐字节一致，18次有效裁剪（包含多特效组），名义合成像素 3,225,600→1,193,209（−63.0%）。粒子8组、522活粒子的像素读回与第一次完全相同：12/98,304像素，15个通道最大/总差1/15，CPU展开逐字节相同、GL无错误。原始 log data/v11-recovery-visual.log。
- 新云环境逆序 both→legacy，同 executable、同存档、同100%密度、全视野、12逻辑步、12帧。两组0–12每步状态、RNG摘要和四项实体计数一致，末步239 Boss / 298 actor / 816 projectile / 39 effects。总墙钟34.718→28.599s（−17.62%），display墙钟19.135→13.588s（−28.99%），logic墙钟15.487→14.952s。display主线程CPU9.504→7.708s，display全进程CPU98.012→68.024 CPU秒（−30.60%）。此前首轮不同环境短配对总41.055→26.826s、display19.203→13.944s，方向一致，但不以更大降幅做正式结论。
- 两者均209次地面特效，开启时209/209裁剪，名义合成像素433382400→88142176（−79.66%）。合开新复测有3241实例批次、105253普通粒子、上传2947084B，占此轮实际绘制粒子约40%。首绘 telemetry最大11帧两组相同；平均约1.14帧，受真实调度波动，不能声称所有时序完全相同。
- 默认启用局部裁剪和支持OpenGL3.3 compatibility的普通粒子实例绘制；保留独立 legacy 开关。组合的CPU和墙钟改善在两次短配对同向，粒子独立净收益受机器负载和驱动影响；第一轮 ground-only 渲染略快于两项合开，不对实例化单项宣称独立提速。12 ticks 是短配对，完整120 ticks和Windows RTX硬件待测。原始 log data/v11-recovery-pair.log。
