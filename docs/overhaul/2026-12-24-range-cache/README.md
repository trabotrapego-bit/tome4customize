# 同范围技能共享查询缓存（v11 后续）

## 透明范围：已实现，整场收益等待固定存档 A/B

overhaul/src/fov.c 中只对没有动态遮挡回调的 native circle/cone 保存原始 FOV 坐标访问序列，保留重复坐标和插入顺序；命中时重建调用者的独立 grids 表。键包含地图宽高、范围中心、半径、锥角与方向、原始起点、FOV shape/algorithm/permissiveness/actor vision。Lua VM 本地 256 槽，最多 512 坐标/槽（约1 MiB）；超长、小半径、有动态遮挡的查询回退。跨不同技能和角色可在完全相同几何时共享。不跳过路径、目标选择、格子事件、命中、友军概率或战斗副作用，不读写战斗 RNG。环境变量 TE4_RANGE_CACHE=legacy 可关闭；core.fov.projection_geometry_cache() 返回 hit/miss/overflow。

使用原项目 LuaJIT 2.0.2 和 FOV 静态库构建独立 C harness，调用改动后的实际 native 函数：1536 组透明圆/锥、八地图形、两算法、六半径、边角与中心、预存格表，精确比较 Lua pairs 迭代序列；修改第一次返回的 grids 后重测无污染；有回调的遮挡始终回退，动态遮挡和回调次序一致；改变 FOV 全局设置结果与旧路径一致。

15k 次实际 native 调用、每组三次交替重复，按 CPU 毫秒中位数：
- 圆 radius3/reuse3：54.2→50.6ms，−6.7%；reuse6：64.2→51.1ms，−20.5%。
- 圆 radius6/reuse3：137.0→121.8ms，−11.1%；reuse6：129.8→118.4ms，−8.8%。
- 圆 radius10/reuse3：299.6→261.7ms，−12.6%；reuse6：264.8→239.9ms，−9.4%。
- 锥主要是 1–9% 降幅，某些半径、低命中组合约4%退步；纯几何本来已是 v9 native 快路径。
原始数据 transparent-native-15k.tsv。这是隔离几何专项，不能将其等同完整战斗提速。v11 默认地形阻挡 ball 定义370处、cone 定义42处，显式 pass_terrain/no_restrict 的球形样例少于十处，透明路径实际覆盖预计有限。

## 默认地形范围：仅实验候选，暂不默认启用

terrain-cache-opt-in.patch 叠加于透明补丁。仅 TE4_RANGE_CACHE=terrain 时启用 stock terrain-only circle。要求原始地图、原始 check、默认 block_radius、无实体阻挡、不需要玩家知识、非自定义过滤，半径2–12格，精确原始 FOV 顺序。只记录实际 FOV 检查的地形格子身份和每个不同地形的 stock block_move/door/pass_projectile 结果。命中前逐格核对当前地形身份，再逐种地形核对当前阻挡状态，地图替换、门开关及原地字段变化均能失效。任何自定义 check/block_move/pass_projectile、动态条件或类替换回退原回调；一次查询出现自定义回调后，余下检查完全走旧回调，不接受缓存。实际 AI/伤害事件仍正常运行。格子输出仍重新按原始顺序插入，目标列表不共享。范围缓存仅当前地图局部，128槽有界，不保存存档、Actor 或 RNG。候选尚未完整游戏内验收。

使用实际 LuaJIT/FOV 执行有墙、门、透明阻挡材质的30×18 synthetic map，stock check 方法语义与现项目一致；990种案例（hex仅支持recursive，按现客户端限制）、两次等价对比，以及同对象直接修改字段、地图替换、自定义回调次数检验通过。按3000调用/3次交替测试，重复两次同范围的中位耗时改善25.2%/27.8%/29.6%（半径3/6/10），重复三次改善39.5%/42.3%/44.9%，六次改善55.9%/59.0%/60.9%。每次不同范围则退步11.8%/14.0%/14.7%，故必须测真实命中率；不可仅根据专项默认开启。建议真实400 Boss基准测命中，若低于1/3或实战净退步则先保持默认透明模式。

terrain-shared-grid-3k.tsv 为原始数据，terrain-test-fixture.lua 是独立 mock 数据驱动。没有声称测试 Windows 或正式存档。实际固定存档与逐tick状态/RNG验收必须由整合者做。

复现：以已经成功编译项目的 CMake/Ninja src/fov.c.o 同样的 DEFINES、FLAGS、INCLUDES，编译本目录 range-cache-native-harness.c，另加 -ffunction-sections -fdata-sections、项目构建 libte4-runtime.a、-Wl,--gc-sections -lm -ldl。执行 harness overhaul/benchmarks/randboss/range_cache_checks.lua timing 即可跑透明测试及微基准。地形实验另外定义 -DTE4_TERRAIN_PROTOTYPE，将 ProjectionTerrainCache.lua 包在 local terrain=(function() ... end)() 内，拼接 terrain-test-fixture.lua，运行 TE4_RANGE_CACHE=terrain harness generated-test.lua。该独立 harness 使用项目的实际 LuaJIT/FOV 静态库，避免读取 VFS 或启动渲染。

### r3 实际混战
120 tick、100%密度、真实战斗、透明缓存开关组均在 tick20 出现状态分叉（同 RNG）；开启组累计 hit=0、miss=0、overflow=0。说明现有透明快路径在该混战负载没有覆盖。优先评估普通地形范围的 opt-in 候选。

### 实际地形缓存 19 tick A/B（100%密度）
相同 executable、原始固定存档、两组逐步状态/RNG 完全一致，540/540视野，全部19个渲染帧无 gameplay RNG 变化。关闭 23.038s（逻辑11.569s，渲染11.411s），terrain 实验开启 23.449s（逻辑11.889s，渲染11.506s）；hit 300、miss 585、invalid 7、custom 208（命中率33.9%）。本次实际全局逻辑 +2.76%、总耗时 +1.78%，未测得净收益，保留显式 opt-in，不默认启用并禁止宣称整体提速。原始数据见 terrain-19-comparison.json 和 terrain-19-verification.json。
