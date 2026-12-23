# 400 Boss 均衡高生命压力存档（2026-12-24）

## 固定输入
- Overhaul v12 `3e60c0d783683d4a672f6005f3b8eccca009ec6b` 原生随机 Boss 构造器，seed 50127；25 个当前主模块允许的职业，各16名，400名50级Boss。排除原生 `not_on_random_boss` 的 Adventurer、None、Stone Warden、Tutorial Adventurer、Wanderer；本测试没有启用外部 DLC 职业。
- 职业计划与位置分别随机打乱，Boss 种族/技能/装备仍由原生生成器选择。400个独立格子、159600个有向敌对关系。
- 通过原生 life/max_life 直接增加 1,000,000；原始属性保留。生成后生命范围 1,000,893.8–1,002,268.3015638402。保存于 turn 0，未发生任何战斗 tick。
- `game.teag` SHA256 `058606d82b8359755a5562c94b6b2861d151b07005a221473d7b765499e8f2f8`。完整文件哈希见 source-hashes.json，逐Boss职业、种族、坐标、HP见 stress-roster.json。
- 重载核实每个实体的唯一slot、职业、坐标和HP。旧引擎文本序列化小数造成至多 4.03e-8 HP 的舍入，重载校验容限1e-7；两版本共享完全相同的存档文件，重载后的状态摘要须严格一致。
- 固定存档单独打包，原 400 Boss 历史档不修改。此基准的伤害/AI 可能受高最大生命影响，应独立留档。

## 重现
在含发行版原生引擎的源码根目录运行（Windows 使用 `py -3`）：
```sh
python3 overhaul/benchmarks/randboss/run_fixture.py --balanced-classes --hp-bonus 1000000 --generate-only --timeout 600
# 使用同一份已生成或解压的 home，而不重新生成
python3 overhaul/benchmarks/randboss/run_fixture.py --fixture /path/to/home --ticks 30 --densities 100 --render-modes both --range-modes legacy --trace-every-step --presentation-checks --render-cpu --require-instancing --timeout 600
```
两版本（v12统一使用本版arena.lua、fixture.lua、run_fixture.py测试脚本；不修改v12生产代码）保持两个可选shader cache关闭，实例化/区域裁剪开启、范围实验缓存关闭。1920×1080、100%粒子、540/540全场可见、同云端 llvmpipe 软件 GL、本机 LuaJIT 2.0.2、同原生 Release 构建。

## 30 tick 实际观测
| 100% 粒子 | v12 原版 | v13 修正陨石后 |
|---|---:|---:|
| 墙钟秒 | 68.166 | 67.139 |
| 逻辑秒 | 30.426 | 29.020 |
| 画面秒 | 37.620 | 37.977 |
| 实际显示帧 | 30 | 30 |
| 存活Boss（每一步） | 400 | 400 |
| 最后投射物 | 957 | 1078 |
| 最后地图效果 | 99 | 96 |
| 最后actor数（含召唤物） | 517 | 495 |
| 渲染前后战斗RNG不变 | 30/30 | 30/30 |

观测差：总 −1.51%，逻辑 −4.62%，display +0.95%。严格配对门槛失败：完全相同的初始状态和 SFMT 摘要，第1tick轨迹已不同。以 v12 单独重复第1tick 时，旧版自身也不复现第一次轨迹，但该次重复的第0–1tick 与修复后的 v13 完全一致。第一处可见差异在 Illuminate 的召唤物范围判定附近（Ghast 的抗致盲记录有/无），需要记录首次真实随机调用与召唤物坐标/身份后才能确认根因。每次压力均持续400Boss，不把不同投射物/地图效果负载误当实现加速。

最初 v13 对照发现第13tick display 消耗战斗 RNG，后续错误导致该次计时无效，原证据保留在 v13-before-meteor-fix-failed-trace.tsv。定位到原有 `Anomaly Meteor` 将落地伤害、地形、眩晕绑在 `particleEmitter.on_remove`（由 Map:removeParticleEmitters 调用），技能随显示更新时机结算。修正与 Meteor Rain / Meteoric Crash 一致，技能行动期结算，粒子只显示，明确修正了眩晕来源为施法者。该修正影响旧陨石由动画驱动的结算时机；其他伤害、半径、持续时间、随机几率和地形规则保留。

针对陨石的独立实机回归：在400 Boss固定存档的临时副本调用原生 Paradox Mage 的 Anomaly Meteor，技能阶段完成 damage 和 stun 的两次投射，主动删除陨石发射器后战斗状态/RNG逐字节摘要保持一致。使用上述运行命令附加 `--meteor-check`，单独完成回归后退出；原始存档哈希未修改。记录见 meteor-logic-check.tsv。
