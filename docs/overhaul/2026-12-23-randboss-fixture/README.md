# 400 Boss 固定战前存档（云端第四阶段）

目标：在全部 400 名 50 级随机 Boss 生成之后、第一逻辑步之前保存，后续 A/B 测试都从同一不可变的快照恢复。禁止通过重新生成同一 seed 的阵容来替代快照。

- 普通 T-Engine 存档（game.teag、world.teaw 等），试验角色 ArenaObserver，全新隔离 home。实际第 **0** tick 存档、保存完成后仍为第 0 tick；400 名 Boss，25 类职业、4,429 个主动技能、159,600 个有向敌对关系、444 个阵容实体（包含旁观者与初始召唤物）。
- game.teag 有 7,468 个 ZIP 条目，8,530,919 字节，SHA256 `4d8a4823cacc22a02711ba622f1f67b39b5d2765bb60ea31fa3e6f7da40d929c`，CRC 已通过。保存原始 level 的 `arena_fixture` 元数据，其中包括生成结束时的精确 SFMT 状态与正常分布 spare 样本，非只保存 seed。
- `rng.getState()` / `rng.setState()` 使用版本化字段与明确字节序，无结构体 padding，导入验证长度、版本、随机索引等。原生测试在 1,234 次随机取值及一次正态采样后捕获状态、重设 seed、恢复并比较剩余正态样本和 1,000 次随机字，PASS。
- 读取快照后重新构造临时阵营和旁观者运行时闭包（不把带 upvalue 的测试闭包存入存档），确认严格第 0 tick、400 个活 Boss、逐对敌对及稳定 arena_slot。等加载、材质与 UI 初始化完毕后才恢复 SFMT，随后开放战斗。
- 对每份克隆在启动之前比较存档 SHA256；原始 fixture 不启动、不覆盖，全部测试完成后再次检查源哈希。保存前指纹也记录；实测保存前与加载后指纹不同（具体字段差异待逐项核查），三次加载后的初始指纹一致。配对基准以**已加载后、尚未战斗的 tick 0** 为比较点。
- 各轮导出 tick 0/1/10/20/30，首领存活数、演员数、投射物数、地图效果数、核心角色状态/装备/技能指纹及 SFMT 状态指纹。输出可用来判断初始读取一致与否，以及首次战斗轨迹分叉；数据为选取的逻辑状态，不是全内存快照。
- 实验只比较同一 LuaJIT 2.0.2 原生 Linux 版本；LuaJIT 2.1 的存档独立生成。原有 Windows 计时入口尚未移植本快照模式。

## 运行
构建新引擎后：
```bash
python3 overhaul/benchmarks/randboss/run_fixture.py --count 400 --ticks 30 --densities 100 100 25
# 重用之前的原始快照目录（不会修改它）：
python3 overhaul/benchmarks/randboss/run_fixture.py --fixture /absolute/path/to/extracted/home --count 400 --ticks 30 --densities 100 100 25
```
运行器产生单独的测试引擎和隔离目录，依次复制同一来源并运行，生成 `source-hashes.json`、`comparison.json`、逐次 `trace.tsv`。同一密度连续两次建立重复基线，25% 密度建立干预组。只在初始/轨迹匹配的情况下才能把它们用于纯性能对照；本测试没有比较 FPS 或耗时。

## 实测结果

三份游戏存档完全同字节，原始文件复核未发生修改。加载后初始 Boss 状态指纹均为 `f974a5071764548fe213fc1ef8560112`、RNG 指纹 `e0b456693b4ce5f21df4a7824fa3a6c2`。第一逻辑步状态指纹同为 `467868909271ee4478d3c10eb3934a9c`，RNG 同为 `824adaf0a1ed915e9790fed59c248bf4`。第 10 步起三个样本均有状态和 RNG 分叉。

| 固定快照读档 | tick 0 活 Boss | tick 1 活 Boss | tick 10 活 Boss | tick 20 活 Boss | tick 30 活 Boss |
| --- | ---: | ---: | ---: | ---: | ---: |
| 100% A | 400 | 400 | 318 | 164 | 112 |
| 100% B | 400 | 400 | 318 | 153 | 113 |
| 25% C | 400 | 400 | 310 | 163 | 92 |

同密度 A/B 已在第 10 步产生不同的投射物/实体数及 RNG 指纹，故运行器如预期发出 DIVERGENCE 并拒绝把这批样本视作配对的全程战斗性能基准。查到动态召唤物的新 UID 在两次试验不同（两个树人位置完全相同而 ID 分别 13741/13742 与 13782/13783），随后第二次出现额外的 bloated ooze。屏幕抖动、飘字、音效选择仍直接调用游戏 RNG，以及共享 Entity UID 分配器，均为后续审计线索；尚未验证是哪一路首先导致实际分叉。数据见 `data/comparison.json` 和 `data/divergence.txt`。
