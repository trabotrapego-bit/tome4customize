# 05　可复查的开局、近战与法术算例

[系统导读](README.md) · [战斗结算](04-combat.md) · [职业速查](06-classes.md)

这里区分三种证据。**存档值**来自实际游戏创建的一级角色。**函数复算**使用本工程 LuaJIT 2.0.2 执行从原版提取的函数，给定角色数据，替代地图、目标选择、额外天赋与回调等依赖。**假设场景**为解释顺序而指定敌人、随机值或法术强度。后两类不代表实机战斗记录。

## 1. 一级 Cornac 狂战士的基准

本机使用已有的 `.win/tests/20261216-225658-241409/` 回归档。`result.json` 记录一级、Trollmire 第一层、生命 132。读取其中 `home/T-Engine/4.0/tome/save/overhaultest/game.teag`，按 `main` 的 `player` 引用定位角色，再按 `inven` 的对象引用定位主手和身体装备。核对时只读序列化字段，不执行存档中的代码。该目录为本地测试产物，其他机器可用 [Test-Overhaul.cmd](../../Test-Overhaul.cmd) 建同条件的新档。

**建角条件**　Maj'Eyal、Normal、Adventure、Human、Cornac、Warrior、Berserker，保留预设天赋，跳过初始手动加点。以下是本次存档的观测值。

| 角色或物品字段 | 存档值 | 从源码解释 |
| --- | --- | --- |
| `stats[1..7]` | `15, 11, 10, 10, 10, 13, 50` | 对应 STR、DEX、MAG、WIL、CUN、CON、LCK，`inc_stats` 七项均为 0 |
| `rank / fixed_rating / life_rating` | `3 / true / 13` | [Cornac 的 10 · L184](../../original/lua-1.7.6/game/modules/tome/data/birth/races/human.lua#L184) 加 [Berserker 的 3 · L102](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L102) |
| `life / max_life` | `132 / 132` | [Warrior 初值 120 · L40](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L40) 加 [体质增量 3 × 4 · L4083](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4083) |
| 未分配点 | 属性 3、职业 3、通用 2、类别 1、绝技 0 | 默认点池和种族额外点数 |
| `talents` | 五个职业预设各 1，另有普攻、体力池和三个纹身 | [职业表 · L78](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L78) 只解释其中五项。体力池来自 [learnPool · L5241](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5241) |
| `stamina / max_stamina / stamina_regen` | `100 / 100 / 0.3` | 回复量按基础回合处理 |
| 铁制巨剑 `combat` | `dam=14, apr=1, physcrit=2.5, damrange=1.6, physspeed=1, dammod.str=1.2` | [dam 由 rngavg(13,19) 生成 · L39](../../original/lua-1.7.6/game/modules/tome/data/general/objects/2hswords.lua#L39)。14 只适用于这把剑 |
| 铁锁甲 `wielder` | `combat_armor=4, combat_def=2, fatigue=12` | [装备加成 · L44](../../original/lua-1.7.6/game/modules/tome/data/general/objects/heavy-armors.lua#L44) 已写入角色同名字段。角色的 `combat_armor_hardiness` 原始字段为 0 |

### 从这些字段复算战斗值

按存档输入，保留重甲、战斗精准和武器精通，假设没有额外效果或特殊回调。数值为 LuaJIT 函数输出，表中小数已舍入。

| 计算量 | 结果 | 形成过程 |
| --- | ---: | --- |
| 三项训练的有效等级 | 1.3 | 每项原始 1 级，`technique/combat-training` 精通修正 0.3 |
| 物理强度 | 32 | 原始 `15 + 30 = 45`，分段缩放后 `floor(20 + 25/2)` |
| 近战命中 | 21 | 基础 4、敏捷贡献 1、[精准训练 · L168](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L168) 16 |
| 防御 / 物理豁免 | 2 / 9 | 防御 `floor(2 + 0.7)`，豁免 `floor((15 + 13) × 0.35)` |
| 护甲 / 护甲硬度 | 6.3351 / 47.8578% | 铁锁甲加 [重甲训练 · L59](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L59)。硬度从 [30 的基础项 · L1358](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1358) 起算 |
| 基础物理暴击率 / APR | 2.5% / 1 | 来自这一把剑，未计防守方减暴击等 |
| 武器训练增幅 | 33.9935% | `√(1.3/5) / 1.5` |
| 武器伤害系数 | 1.09161 | `1 + 0.5 × (√(14/10) − 1)` |
| 武器基础伤害 | 24.8251 | 属性项 `15 × 1.2 = 18`，再用 [combatDamage · L1687](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1687)。传给浮动函数的另一端为 `24.8251 × 1.6 ≈ 39.7202` |
| 升 2 级的生命增长项 | 14.95 | [getRankLifeAdjust(13) · L1851](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L1851)，将等级输入切换为 2。未在此档实际升级 |

**复查提示**　新档若抽到不同的 `dam`，先重算武器伤害系数和基础伤害。其余样本条件相同时，训练倍率、力量和初始生命不应随这次抽取改变。

## 2. Stunning Blow 从点击到震慑

[T_STUNNING_BLOW_ASSAULT · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/2h-assault.lua#L21) 默认冷却 8，基础体力费用 8，距离 1，天赋类型为 `technique/2hweapon-assault`。[hasTwoHandedWeapon · L2535](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2535) 检查缴械、主手槽和 `twohanded`。`on_pre_use` 与 `action` 都检查武器，后者还验证目标与可投射性。

### 一次施放付几次费

在隔离测试中，直接调用原版 `action`，将 `attackTargetWith` 替换成返回指定命中结果的计数函数。以下为调用计数，费用与冷却列则按[引擎收尾 · L197](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L197)和[模块收费 · L6328](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6328)推导。

| 输入 | action 返回 | 攻击调用 | setEffect 尝试 | 常规费用与冷却 |
| --- | --- | ---: | ---: | --- |
| 没选到目标 | `nil` | 0 | 0 | 不进入正常扣费、冷却 |
| 有效目标，两击都未命中 | `true` | 2 | 0 | 一次体力费、一次行动，开始冷却 |
| 两击均命中且 `canBe("stun")` 均通过 | `true` | 2 | 2 | 同上，仍只收一次天赋费用 |

[原版费用函数 · L66](../../original/lua-1.7.6/game/modules/tome/data/resources.lua#L66) 对 12 疲劳算得 `8 × 1.12 = 8.96` 体力。若体力起始为 100，则扣费当下为 91.04。下一次能行动前可能已回复，不能直接用两个界面截图的体力差判断扣费。按 [武器速度 · L386](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L386) 和 [combatSpeed · L1439](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1439)，样本的单次行动消耗为 1000 能量，未计加速、额外资源消耗及特殊触发。

### 一击的数值

[每击倍率 · L1835](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1835) 为 `0.5 + 0.2 × √(有效等级/5)`。[震慑基础时长 · L31](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/2h-assault.lua#L31) 对 `combatTalentScale(t,3,7)` 向下取整再封顶 10。

| 投入点数 | 有效等级 | 每击倍率 | 每击尝试的基础时长 |
| ---: | ---: | ---: | ---: |
| 1 | 1.3 | 60.1980% | 3 |
| 5 | 6.5 | 72.8035% | 8 |

**假设场景**　第一击面对可见敌人，敌方防御 11、护甲 8、硬度 40%、物理抗性 20%。取本击浮动后伤害 30，不触发闪避、偏转、暴击、穿透、附伤或护盾。

1. 命中 21 对防御 11，`checkHit` 给出 75%。以下只计算已经命中的情况。
2. 巨剑 APR 为 1，剩余护甲 `8 − 1 = 7`，硬度可覆盖 `30 × 0.4 = 12`，实际扣 7，剩 23。
3. 一点天赋的本击投射量约为 `23 × 0.60198039 = 13.84555`。20% 物抗后约为 `11.07644`。
4. 命中后还要独立判断震慑免疫和物理豁免。首击可能改变目标状态，第二击会重新判定。两次尝试不会自动把 3 回合叠成 6 回合。

### 震慑的边界条件

假设强度 32、基础时长 3，传入 [on_set_temporary_effect · L7651](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7651)。用固定随机返回值检查各分支，无额外回调或减时。表中的概率指目标成功豁免的机会。

| 目标物理豁免 | 豁免概率 | 结果 |
| ---: | ---: | --- |
| 20 | 20% | 未豁免时保留 3 回合，跨阶差为 1 |
| 32 | 50% | 即使计算时长为 3，豁免成功仍会拒绝主效果 |
| 42 | 75% | 未豁免时目标时长为 1.5，随机取 1 或 2，本次取 1 |
| 52 | 95% | 默认最低时长为 0，即便未通过豁免掷骰，计算时长也已降到 0 |

另测 `stun_immune=1` 时，`canBe("stun")` 阻止进入上述判定。改控制稳定性要分别选定免疫、豁免概率、成功后的时长，以及重施策略。

## 3. Archmage 的 Flame 怎样变成持续火伤

[Archmage · L190](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/mage.lua#L190) 预设 `spell/fire` 开放、修正 0.3，并 [学习 T_FLAME · L208](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/mage.lua#L208)。[树定义 · L23](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L23) 赋予施法和沉默检查标志。[Flame · L20](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/fire.lua#L20) 的基础法力费 12、冷却 3、距离 10。假如同样有 12 疲劳，法力费函数输出 `12 × 1.24 = 14.88`。这里没有假设法师出生就穿狂战士的装备。

### 投射形态和伤害

**假设场景**　令最终法术强度为 30，无暴击、无宽光束特殊能力、无额外增伤。[combatTalentSpellDamage(t,25,290) · L1822](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1822) 定义 `F(L) = 1 + 0.8 × (√L − 1)`，投射前伤害为 `rescaleDamage((25 + 30) × F(L) × 290 / ((25 + 100) × F(5)))`。

| 投入点数 | 有效等级 L | 目标形态 | 原版 getDamage 输出 |
| ---: | ---: | --- | ---: |
| 1 | 1.3 | bolt | 84.63375 |
| 3 | 3.9 | bolt | 138.02008 |
| 4 | 5.2 | beam | 157.78262 |
| 5 | 6.5 | beam | 175.27358 |

[目标形态 · L34](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/fire.lua#L34) 和 [实际执行 · L49](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/fire.lua#L49) 分别判断有效等级 5。通常低于 5 用 `projectile`，达到 5 用 `project`。[thaumaturgyCheck · L122](../../original/lua-1.7.6/game/modules/tome/data/talents/spells/spells.lua#L122) 有宽光束的特殊分支。调整精通还能提前或推迟形态变化，不能只比较伤害百分比。

### 为什么不能用一次火伤推断整招

- [FIREBURN · L1187](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L1187) 接受数字时默认立即投射 50%，余下分 3 回合。用上表第一行调用该函数，立即提交火伤 42.31687，再给 `EFF_BURNING` 每回合 14.10562。函数返回的是初始份额，不能当作全程扣血。
- [BURNING · L418](../../original/lua-1.7.6/game/modules/tome/data/timed_effects/physical.lua#L418) 是 **physical 类负面状态**，`on_timeout` 造成 **FIRE 类型伤害**。状态分类影响清除与免疫，伤害类型决定增伤和抗性。FIREBURN 这里没有传 `apply_power`，因此不会套用上一例的物理豁免对抗。
- [重复燃烧 · L428](../../original/lua-1.7.6/game/modules/tome/data/timed_effects/physical.lua#L428) 将旧剩余伤害和新总伤害相加，时长用新旧时长平均后向上取整，再反算每回合伤害。例子中，旧效果余 2 回合、每回合 10，新效果 3 回合、每回合 10，原版 `on_merge` 得 3 回合、每回合约 16.6667。
- 每次燃烧重新进入 [FIRE 投射器 · L789](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L789)。固定减伤按每次伤害处理，期间净化、抗性变化和目标死亡都会改变总损血。把持续伤害改成立即伤害，即使名义总量相同，也会改变护盾和固定减伤的实际收益。

## 验证边界

本次检查包含只读存档字段、原版数值函数、替代攻击结果的技能分支、指定随机数的豁免测试，以及火伤拆分和合并。没有运行新的完整 GUI 战斗，未测随机分布、装备全排列、所有天赋互动和付费扩展。下一次实际改动可按[系统导读的回归清单](README.md)选择需要实机验证的项目。
