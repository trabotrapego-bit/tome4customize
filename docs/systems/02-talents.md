# 02　天赋、资源与行动时间

[系统导读](README.md) · [角色与职业](01-character.md) · [装备](03-equipment.md)

## 1. 从文件找到一个天赋

以 `T_STUNNING_BLOW_ASSAULT` 为例，显示名为 Stunning Blow。

1. [天赋总入口 · L300](../../original/lua-1.7.6/game/modules/tome/data/talents.lua#L300) 载入各体系文件。[techniques.lua · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L21) 先声明 `technique/2hweapon-assault`，再 [载入 2h-assault.lua · L414](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L414)。路径、树 ID 和天赋 ID 是三个不同的查找键。
2. [模块的 newTalent 包装 · L60](../../original/lua-1.7.6/game/modules/tome/data/talents.lua#L60) 从树复制 `generic`、`is_spell`、`no_silence`、`is_mind`、`speed` 等标志，处理 AI 战术标签和图片。比如 [combat-training · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L42) 整棵树的天赋都用通用点。
3. [引擎的 newTalent · L65](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L65) 用 `short_name` 或 `name` 转大写、处理空格和撇号，前缀 `T_`，存入 `talents_def` 并挂到树的天赋列表。旧档、出生表、物品、AI 和其他天赋都可能引用 ID。改显示名时显式保留旧 `short_name`。
4. [具体定义 · L21](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/2h-assault.lua#L21) 的 `type={树名, 阶序}`、`require`、`points` 参与学习，`range/target/requires_target` 决定选敌，`tactical` 服务 AI，`action` 实际执行，`info` 用于说明。显示值与实际伤害应尽量复用同一个计算函数。

## 2. 谁能学、花什么点、学了几级

| 层次 | 入口与规则 |
| --- | --- |
| 开树 | [加点界面 · L434](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L434) 检查类别点与树的最低等级。锁定树可花点开启，已开树通常可再强化一次，基础精通 +0.2 |
| 普通学习 | [learnTalent · L378](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L378) 检查职业点或通用点，调用 `canLearnTalent` 和 [getMaxTPoints · L171](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L171)，再强制学入并扣点。`points=1` 固定上限 1，其他天赋还看超 50 级修正与 `talents_inc_cap` |
| 前置条件 | [引擎 canLearnTalent · L742](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L742) 默认按原始等级 +1 求 `require`。可要求有效属性、角色等级、特殊条件、其他天赋或出生描述符。通常需已开树，阶序 n 还要求同树已知至少 n−1 个更低阶天赋。[模块层 · L6985](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6985) 追加进化互斥检查 |
| 实际写入 | [引擎 learnTalent · L550](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L550) 维护快捷栏、列表、等级，调用 `on_learn` 并重建 `passives`。[模块层 · L5115](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5115) 负责回调注册、近期学习记录、魔法与反魔标志、资源池等。脚本直接强制学入可以绕过面板的点数和前置检查 |
| 洗点 | [是否可退 · L353](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L353) 还看装备授予等级、建角阶段、战斗状态与依赖。[默认历史长度 · L5100](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5100) 是职业 4、通用 3。[unlearnTalent · L5284](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5284) 要清理回调、池引用、持续天赋及关联状态，不能只把数字减一 |

Stunning Blow 为第一阶、5 点上限，[techs_req1 · L99](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/techniques.lua#L99) 对要学的第 n 点要求力量 `12 + 2 × (n − 1)`、角色等级至少 `n − 1`。样本狂战士出生时能以力量 15 持有通常要求力量 16 的重甲训练和 18 的武器精通，原因见[出生强制学习](01-character.md)与[重甲训练 · L39](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L39)、[武器精通 · L177](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L177)。重甲训练设有 `no_unlearn_last=true`，出生时会保留。武器精通若退点，想按普通流程重新学习时可能受力量门槛限制。

### 原始等级、有效等级与倍率

- [getTalentLevelRaw · L906](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L906) 读 `self.talents[id] or 0`，其中可能包含装备实际授予的等级。`getTalentLevel` 在原始等级大于零时先调用 [alterTalentLevelRaw · L6949](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6949)，叠加单项、全局、法术或自定义等级修正，再乘精通。
- [基础精通 · L936](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L936) 为 `1 + talents_types_mastery[树]`。[模块精通 · L5091](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5091) 再加大类与全局的 `talents_mastery_bonus`。例子中的 `1 × (1 + 0.3) = 1.3`，5 点是 6.5。`setTalentTypeMastery` 接收完整基础倍率，写回时减 1。
- [精通变化 · L955](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L955) 可能先遗忘再重学带 `auto_relearn_passive` 或 `passives` 的天赋，接着调用树的 `on_mastery_change`。[模块包装 · L5357](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5357) 暂时移开近期学习记录。天赋学入和移除逻辑需要成对，避免反复穿脱精通装备后属性累积。

| 数值函数 | 该读法适合检查的内容 |
| --- | --- |
| [combatTalentScale · L1544](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1544) | 默认按有效等级平方根，在 1 和 5 拟合 low、high，可继续外推。常用默认式为 `low + (high−low) × (√等级−1)/(√5−1)`，下限 0 |
| [combatTalentLimit · L1606](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1606) | 向 limit 渐近，默认用有效等级 1.3 和 6.5 拟合两个参考值，常用于概率或有上限的增益 |
| [combatTalentWeaponDamage · L1835](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1835) | 未传额外等级时为 `base + (max−base) × √(有效等级/5)`。参数名 max 并不强制封顶 |
| [combatTalentSpellDamage · L1822](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1822) | 结合施法强度、有效等级与伤害缩放，见[法术算例](05-examples.md) |

## 3. 三种模式的执行和清理

**主动 activated**　[useTalent · L141](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L141) 借助协程支持选目标和确认。普通成功路径如下。

`检查冷却 → Actor:preUseTalent → action → Actor:postUseTalent → startTalentCooldown → post_action`

- [预检查 · L5742](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5742) 包括恐惧、沉默标志、力量来源冲突、行动能量、持续预留、资源余量等。之后还可能经平衡失控、悖论异常、`Actor:preUseTalent`、`callbackOnTalentPre`、混乱、[天赋自己的 on_pre_use · L6002](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6002) 等分支退出。`fake` 用于试算，应防止预览改变角色状态。
- [postUseTalent · L6328](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6328) 首先检查返回值。`action` 返回 `nil/false` 通常不会走正常收费和冷却。它已经造成的自定义副作用不会自动撤回。部分预检查失败，例如 [混乱 · L5953](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5953)，可自行扣行动能量。
- 成功时处理行动、持续开关或资源，发出 [Actor:postUseTalent 与 callbackOnTalentPost · L6520](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6520)。随后 [引擎开始冷却 · L197](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L197)。`ignore_cd` 和第二返回值的 `special.ignore_cd` 等会改变这一步。[getTalentCooldown · L6865](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6865) 求修正值，[startTalentCooldown · L6921](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6921) 写 `talents_cd`。调试触发技还要看 [模块 forceUseTalent · L6618](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6618) 和 [引擎参数 · L434](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L434)，其中 `ignore_ressources` 是源码实际拼写。

**持续 sustained**　[activate · L220](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L220) 通常返回状态表，保存在 `sustain_talents[id]`。开关时 [模块后处理 · L6378](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6378) 负责预留资源、持续消耗、互斥槽和回调。关闭时引擎清理登记的临时值与粒子，执行 `deactivate`，恢复资源边界和回复量，通常在关闭时开始冷却。[True Grit · L101](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/battle-tactics.lua#L101) 同时预留 10 体力、按持续时间改变 drain，并根据损失生命调整抗性和上限，适合追踪跨系统行为。

**被动 passive**　有的天赋提供计算函数，战斗时由 `callTalent` 读取，如武器精通。有的用 `on_learn/on_unlearn` 维护权限，如重甲训练。另一些在 `passives(self,t,p)` 内用 [talentTemporaryValue · L1156](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L1156) 登记临时值，供 [updateTalentPassives · L714](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTalents.lua#L714) 清除再算。仅改变参与公式的属性时，需确认何处触发被动重算。

### 事件回调顺序

[事件表 · L6049](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6049) 列出识别的 `callbackOn…`。[registerCallbacks · L6145](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6145) 默认优先级 0，[排序 · L6113](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6113) 先按优先级从小到大，同值按来源类型和字符串 ID。[fireTalentCheck · L6201](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6201) 遍历副本，分发给状态、装备、角色本身和天赋，累积最后一个为真的返回值。另有 [iterCallbacks · L6237](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6237)，由调用者逐个决定如何合并结果。持续天赋的回调通常只在开启时注册，`passive_callbacks` 是例外。新增事件时检查注册表、触发点、返回值约定和解除路径。

## 4. 资源池与疲劳

[defineResource · L45](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorResource.lua#L45) 建立当前值、边界、回复字段、动态方法和 `sustain_*/drain_*` 键。[learnPool · L5241](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5241) 依据天赋的消耗、预留或持续消耗字段关联资源池，[checkPool · L5224](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5224) 用 `resource_pool_refs` 跟踪来源。最后一个来源被移除时可能连带遗忘资源池。学入、遗忘和[读档 · L333](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L333) 后留意 [recomputeRegenResources · L183](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorResource.lua#L183)，它会为当前可用资源重建回复函数。

| 定义 | 预检查和实际结算 |
| --- | --- |
| `stamina / mana` | 令 `F = combatFatigue()`。常规体力倍率 `1 + F/100`，法力倍率 `1 + 2F/100`。[资源定义 · L66](../../original/lua-1.7.6/game/modules/tome/data/resources.lua#L66) 中，`EFF_ADRENALINE_SURGE` 可让体力费用在预检时按 0 计算。[疲劳计算 · L1872](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1872) 会考虑减疲劳天赋和下限 |
| `sustain_stamina` 等 | 根据资源方向降低上限或抬高下限，开启时记录实际预留量，关闭时返还边界 |
| `drain_stamina` 等 | 修改每基础回合的回复。函数式费用在 [actBase · L590](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L590) 重算 |
| `invert_values` | 如 [Equilibrium · L80](../../original/lua-1.7.6/game/modules/tome/data/resources.lua#L80)，使用会增加资源值，还可能触发独立失败检查 |

一个容易引入的差异是 [预检 · L5840](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5840) 先乘 `cost_factor(check=true)` 再经 `alterTalentCost`，[实际扣费 · L6504](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6504) 先经 `alterTalentCost` 再乘 `cost_factor(check=false)`。原版 [alterTalentCost · L5734](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5734) 直接返回原值。若加固定减免、取整或保底，要用「恰够、差一点、远超」三组余量同时测预检与实际扣费。

## 5. 行动时间和冷却时间

[初始化 · L80](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L80) 设定行动阈值 1000、每 tick 100。[模块 tick · L1579](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L1579) 经 [暂停控制 · L43](../../original/lua-1.7.6/game/engines/default/engine/GameTurnBased.lua#L43) 进入 [tickLevel · L95](../../original/lua-1.7.6/game/engines/default/engine/GameEnergyBased.lua#L95)。地图上的角色有两条计数。

| 计数 | 增长和用途 |
| --- | --- |
| `energyBase` | 每 tick 加 100，足额进入 [actBase · L507](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L507)。通常处理再生、动态消耗、状态计时、`callbackOnActBase`、[冷却递减 · L651](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L651)。无特殊效果时一轮扣 1 |
| `energy.value` | 每 tick 增加 `100 × energy.mod × global_speed`，足额触发 [act · L679](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L679)。一次普通天赋消耗 `1000 × getTalentSpeed(t)`，`no_energy` 可跳过 |

[getTalentSpeedType · L6286](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6286) 优先解释明确的 `speed`，否则依照法术、召唤、射术、技法、精神等选择类型。[getTalentSpeed · L6306](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6306) 还应用 `getEnergy`、特定增益和 hook，最低 0.1。速度系数越小，这次动作消耗越少。提高全局速度会改变同一基础回合内的行动机会，不能据此把冷却也同比缩短。追查「一回合一次」时检查 `turn_procs` 在 [act · L695](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L695) 中重置的位置。

[继续阅读装备的生成与生效](03-equipment.md)
