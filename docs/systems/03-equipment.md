# 03　装备生成、穿脱和物品天赋

[系统导读](README.md) · [天赋与资源](02-talents.md) · [战斗](04-combat.md)

## 1. 地图如何拿到可生成的物品

从初始地图查起。[Trollmire 的物品表 · L20](../../original/lua-1.7.6/game/modules/tome/data/zones/trollmire/objects.lua#L20) 加载 [战役物品表 · L25](../../original/lua-1.7.6/game/modules/tome/data/general/objects/objects-maj-eyal.lua#L25)，再进 [通用物品列表 · L52](../../original/lua-1.7.6/game/modules/tome/data/general/objects/objects.lua#L52)。新建一个物品文件后，先确认目标地图能沿加载链读到它。区域还可定义只在当地出现的实体。

[Entity:loadList · L1179](../../original/lua-1.7.6/game/engines/default/engine/Entity.lua#L1179) 提供 `newEntity`，在 [读取 base · L1225](../../original/lua-1.7.6/game/engines/default/engine/Entity.lua#L1225) 时按 `define_as` 查找并合并模板。武器、防具、词缀都用表描述。以狂战士出生装备为例。

| 层次 | [巨剑 · L20](../../original/lua-1.7.6/game/modules/tome/data/general/objects/2hswords.lua#L20) | [重甲 · L22](../../original/lua-1.7.6/game/modules/tome/data/general/objects/heavy-armors.lua#L22) |
| --- | --- | --- |
| 基类 | `BASE_GREATSWORD`，主手，禁止副手，`twohanded=true`，训练类别 `sword`，伤害浮动上限系数 1.6，速度字段 1 | `BASE_HEAVY_ARMOR`，身体槽，子类 `heavy`，要求 `allow_wear_heavy`，负重 14 |
| 铁制实例 | [力量需求 11 · L39](../../original/lua-1.7.6/game/modules/tome/data/general/objects/2hswords.lua#L39)，材质 1，`combat.dam=rngavg(13,19)`，`apr=1`，`physcrit=2.5`，`dammod={str=1.2}` | [力量需求 14 · L38](../../original/lua-1.7.6/game/modules/tome/data/general/objects/heavy-armors.lua#L38)，材质 1，`wielder` 下 `combat_def=2, combat_armor=4, fatigue=12` |
| 生效位置 | `combat` 保存这件武器用于攻击的参数。[rngavg · L50](../../original/lua-1.7.6/game/engines/default/engine/resolvers.lua#L50) 经解析得到实例值，战斗中还有另一次伤害浮动 | `wielder` 在穿戴时作用于角色。仅放在背包时不会加这 4 点护甲 |

`combat.dam`、角色的 `combat_dam` 和 `inc_damage[伤害类型]` 参与不同步骤。前者是武器伤害计算的一个输入，第二项进入角色物理强度，第三项在伤害投射中增伤。详见[伤害链](04-combat.md)。

## 2. 同一模板的三条生成路径

### 普通掉落与词缀

1. [Game 安装过滤函数 · L444](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L444)，由 [Zone:makeEntity · L389](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L389) 调用。模块的 [entityFilterAlter · L1357](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L1357) 可先改写掉落条件，[entityFilter · L1460](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L1460) 检查力量来源、区域材料等级等。[computeRarities · L214](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L214) 依据等级、`level_range` 和 `rarity` 算权重。同等条件下 rarity 越高权重越低，超出等级范围也可能只是降低权重。查不到掉落时应同时检查物品列表、过滤、等级与权重。
2. [完成实例 · L454](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L454) 时传入 `ego_filter` 或 `ego_chance`。[finishEntity · L631](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L631) 先解析基础实体，再处理附加项和非唯一物品的随机词缀，支持自然抽取、指定尝试和强制词缀。[egoFilter · L1669](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L1669) 进一步筛选。应用后可再次解析，最后调用 [resolve(nil, true) · L743](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L743)。
3. [applyEgo · L533](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L533) 保留原始副本，克隆并按需解析词缀，按规则合并，记录 `ego_list`。[模块规则 · L38](../../original/lua-1.7.6/game/modules/tome/class/Zone.lua#L38) 对命中、暴击、击杀等特殊效果使用列表追加。[of massacre · L46](../../original/lua-1.7.6/game/modules/tome/data/general/objects/egos/weapon.lua#L46) 增加武器 `combat.dam`，[quick · L59](../../original/lua-1.7.6/game/modules/tome/data/general/objects/egos/weapon.lua#L59) 在 `wielder` 上给命中、敏捷和物理速度。改某条词缀会波及所有引用该池的基础物品。
4. 指定实体另查 [makeEntityByName · L474](../../original/lua-1.7.6/game/engines/default/engine/Zone.lua#L474)。随机神器还涉及 [entityFilterPost · L1583](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L1583)、[generateRandart · L400](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L400)、[addRandartProperties · L747](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L747) 和基类的 `randart_able`。平衡普通词缀后应独立抽查随机神器和固定神器。

### 出生装备

[Berserker 的 equipbirth · L97](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L97) 传入物品过滤器，指定类型、子类型、名称、`autoreq=true` 以及 `ego_chance=-1000`。[equipbirth · L238](../../original/lua-1.7.6/game/modules/tome/resolvers.lua#L238) 以 `__resolve_last=true` 推迟到最后一轮，允许忽略地区材料限制。[calc.equip · L249](../../original/lua-1.7.6/game/modules/tome/resolvers.lua#L249) 调用 [resolveObject · L58](../../original/lua-1.7.6/game/modules/tome/resolvers.lua#L58) 生成并尝试穿上，`id=true` 对生成物品执行鉴定。强负词缀修正会抑制常规随机词缀，基础武器的 `rngavg` 仍然存在。

**`autoreq` 会影响建角点数。** [自动满足需求 · L124](../../original/lua-1.7.6/game/modules/tome/resolvers.lua#L124) 可以强制升级、学习指定天赋或补属性，并从相应未分配点池扣除。该段主要处理 `level/talent/stat`，像重甲要求的 `flag` 仍要有来源。把初始剑换成高阶武器时，记录装备前后的等级、点池和实际槽位。[auto_equip_filters · L272](../../original/lua-1.7.6/game/modules/tome/resolvers.lua#L272) 负责设置自动装备偏好，和直接发放初始物品分开。

## 3. 穿戴的权限和事件顺序

[defineInventory · L120](../../original/lua-1.7.6/game/modules/tome/load.lua#L120) 声明槽位是否为 `worn`。[角色 body · L54](../../original/lua-1.7.6/game/modules/tome/data/birth/descriptors.lua#L54) 和 [initBody · L73](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L73) 决定该角色有哪些槽与容量。增加槽位时还要更新 [装备栏布局 · L140](../../original/lua-1.7.6/game/modules/tome/load.lua#L140) 和特定身体模板。

1. 用户操作进入 [doWear · L8007](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L8007) 或 [doTakeoff · L8074](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L8074)。处理睡眠、禁止换装、能量消耗、物品移位和失败退回。脚本直接调用底层方法时不一定经过这些规则。
2. [wearObject · L512](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L512) 找目标槽、检查能否穿戴、尝试替换或副手。[模块 canWearObject · L5058](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5058) 查反魔冲突，临时调整物品需求，调用 [引擎条件 · L414](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L414) 后恢复原表。引擎检查槽位、**有效**属性、flag、等级、天赋原始等级、双向槽位互斥和自定义条件。[slotForbidCheck · L4977](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4977) 对允许单手使用双手武器的角色有特例。
3. [addObject · L183](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L183) 进入 `worn` 槽时先调 `onWear`，然后调 `onAddObject`。[模块 onWear · L4549](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4549) 先处理套装等逻辑，[执行 on_wear 和 hook · L4630](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4630)，对 `wielder` 各项调用 `addTemporaryValue`，把 ID 放入 `o.wielded`。再处理物品天赋、回调和双手惩罚等。
4. [removeObject · L294](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L294) 从 `worn` 槽移除时先调 `onTakeoff`，再调 `onRemoveObject`。[模块卸装 · L4718](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4718) 先调 [引擎 onTakeoff · L601](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorInventory.lua#L601) 按 ID 撤销，之后清除自定义过滤器、装备授予的天赋和回调。[关联状态清理 · L4834](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4834) 还检查 `__object_source` 与 `no_source_remove`。
5. [quickSwitchWeapons · L4446](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4446) 将主副手、灵能焦点、箭袋与备用槽逐件移除再加入。`QS_*` 标记为非穿戴，因此可能多次触发携带与穿戴逻辑。直接改 `inven` 表会绕过这些步骤。

| 字段 | 生效时机 | 应验证的差异 |
| --- | --- | --- |
| `carrier` | [加入物品栏 · L4911](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4911) 时生效，移出时对应撤销 | 放背包、穿戴、切到备用槽都可能仍在携带。`carrier_callbacks` 决定回调注册时机 |
| `wielder` | 真正穿戴 | 换回背包后应恢复原值。比如 `inc_stats` 会触发 [属性变化 · L4123](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4123)，同时影响生命或资源 |
| `combat` | 战斗选择该把武器时读取 | 区分主手、副手、徒手、射具和弹药。特效还要看每次攻击的触发点 |
| `power_source` | 生成过滤、装备资格、穿戴副作用 | [反魔装备 · L4683](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4683) 可带来法术强度和施法失败方面的惩罚 |

## 4. 物品怎样连接天赋

- **天赋赋予装备资格。** [Heavy Armour Training · L67](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L67) 的原始等级 1、2、3 依次提供重甲、盾、板甲权限，遗忘时逆向撤销并检查穿戴物。另有 [按甲种计算的训练收益 · L46](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L46)。[combatArmor · L1297](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1297) 和 [combatArmorHardiness · L1329](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1329) 在读取时叠加，[combatCritReduction · L1922](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1922) 也读重甲训练。存档的 `combat_armor=4` 只表示其中一部分。
- **物品直接授予天赋。** `wielder.learn_talent` 或 `carrier.learn_talent` 经 [learnItemTalent · L5179](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5179) 真正学习，优先看 `hard_cap`，常规上限为 `points+2`。分别记录实际授予量和溢出量，通常还会设置初始冷却。[unlearnItemTalent · L5202](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L5202) 先处理活动中的持续天赋，先减溢出，再撤除实际等级。多件装备提供同一天赋时须测不同卸装顺序。
- **物品提高等级。** `talents_add_levels` 等由 [alterTalentLevelRaw · L6949](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6949) 调整已有天赋的计算等级。它和真正学入的等级对学习前置、点数上限与洗点的影响不同。
- **物品主动使用。** [useObjectEnable · L277](../../original/lua-1.7.6/game/modules/tome/class/interface/ActorObjectUse.lua#L277) 将可用物品接入天赋操作，[执行时 · L222](../../original/lua-1.7.6/game/modules/tome/class/interface/ActorObjectUse.lua#L222) 调用物品。[canUseObject · L171](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L171) 有穿戴要求等限制。[use_power · L219](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L219) 调自定义函数，[use_talent · L244](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L244) 暂时改技能等级、忽略常规资源、检查并执行 `action`，再恢复等级。物品自己还处理充能或共享冷却。不要把普通主动天赋的全部收费步骤套在内层 `action` 上。

### 最小回归

同一角色记录「空槽 → 穿戴 → 替换 → 切备用 → 切回 → 卸下 → 存读档」的属性、生命上限、`combatArmor()`、疲劳、天赋原始与有效等级以及活动状态。再做一次不满足需求的替换，检查物品总数、原物所在槽和加成。若数值正确但界面错误，查 [descCombat · L832](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L832)、[getTextualDesc · L1201](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L1201) 和 [getRequirementDesc · L53](../../original/lua-1.7.6/game/modules/tome/class/Object.lua#L53)。

[继续阅读战斗、伤害与状态](04-combat.md)
