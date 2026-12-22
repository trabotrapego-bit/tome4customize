# ToME 1.7.6 原版系统与 Overhaul 开发导读

本笔记以项目中解包的基础游戏和 T-Engine4 为准。**角色的运行时数据集中在 Actor 上。** 职业和种族提供初始数据，天赋和装备既能改变这些数据，也能注册战斗事件。攻击时再读取有效属性、天赋等级和当前装备，经过命中、伤害类型、受击与状态处理，最终改变目标生命和后续行动。

## 从哪里读起

| 想解决的问题 | 文档 |
| --- | --- |
| 开局数值从哪里来，升级如何发点，属性如何换算为战斗值 | [01　角色、职业与成长](01-character.md) |
| 天赋怎样注册、学习、施放和遗忘，资源、疲劳、速度和冷却如何配合 | [02　天赋、资源与行动时间](02-talents.md) |
| 装备从哪里生成，词缀如何合并，穿脱为何会改变天赋和属性 | [03　装备与物品天赋](03-equipment.md) |
| 近战、射击和法术各走哪条路径，抗性、护盾、控制和死亡怎样结算 | [04　战斗、伤害与状态](04-combat.md) |
| 想用具体数字复查修改前后的行为 | [05　一级狂战士、Stunning Blow 与 Flame](05-examples.md) |
| 查某个职业的源码、初始属性、生命与预设天赋 | [06　10 个职业大类与 28 个子职业](06-classes.md) |
| 查哪些职业共享一棵树，哪些已开、锁定或受档案解锁影响 | [07　200 棵静态引用天赋树的职业索引](07-tree-index.md) |

**读法建议**　第一次改职业，可从第 06 章点进子职业定义，再在第 07 章搜索树 ID，确定改动影响面。调试伤害时从第 05 章的分步数字开始，在第 04 章找到第一个偏离预期的阶段。

## 系统如何串起来

`load.lua` 负责注册各类定义，`Game:newGame` 和 `Birther:apply` 把选中的描述符应用到玩家。天赋学习与装备穿脱会改变 Actor。战斗以 Actor 当前状态为输入，死亡和经验又会影响下一轮成长。

```mermaid
flowchart TD
    A["种族、职业、世界与难度"] --> B["Birther.apply 合并初始数据"]
    B --> C["Actor 属性、点池和身体槽位"]
    B --> D["天赋树、精通与已学天赋"]
    B --> E["延迟生成并穿戴出生物品"]
    C -->|"学习要求"| D
    D -->|"装备权限"| E
    E -->|"临时属性与疲劳"| C
    E -->|"授予天赋与等级修正"| D
    C --> F["有效属性、强度、命中和豁免"]
    D --> F
    D --> G["施放、资源、行动与冷却"]
    G --> H["近战或射击"]
    G --> I["法术与其他投射"]
    F --> H
    F --> I
    E -->|"武器和弹药参数"| H
    H -->|"武器结算"| J["伤害类型与抗性"]
    I --> J
    H --> K["状态免疫与豁免"]
    I --> K
    K -->|"临时值与回调"| C
    J --> L["受击、护盾、生命与死亡"]
    L -->|"击杀经验和升级"| C
```

图中箭头表示数据依赖。严格时序见各章。例如眩晕可能由一次攻击命中后追加，燃烧则由特定伤害类型创建，之后每轮重新投射火伤。

### 五个容易混淆的值

| 看到的值 | 还需追踪 |
| --- | --- |
| `stats[id]` | `inc_stats[id]`、`getStat` 参数、`onStatChange`。自然点数、含装备的有效值和衍生战斗值分别计算 |
| `talents[tid]` | 装备授予的真实等级、额外等级、树精通。1 点天赋在 1.3 精通下通常按 1.3 计算 |
| `o.combat.dam` | 武器训练、属性权重、物理强度、武器系数和浮动。不要直接把物品字段作为每击损血 |
| `combat_physresist` | 这是物理豁免的组成项。物理伤害抗性看 `resists[DamageType.PHYSICAL]`，固定减伤另看 `flat_damage_armor` |
| `attackTargetWith` 返回的 `dam` | 继续追踪 projector、`takeHit`、护盾与治疗。看一击是否打到、是否扣血、是否上状态要分别记录 |

## 路线 B 的修改入口

各章带行号的源码链接固定指向 [1.7.6 只读入口](../../original/lua-1.7.6/game/modules/tome/load.lua)，便于改版后继续对照。若编辑器不识别 `#L数字`，按链接标注的行号或函数名定位。**下表链接指向实际可改的开发文件。** 把只读路径前缀 `original/lua-1.7.6/` 换成 `overhaul/`，后面的路径保持一致。

| 改动目标 | 首选开发入口 | 需要一起查的影响 |
| --- | --- | --- |
| 单个职业的属性、可用树、初始装备 | [职业总入口](../../overhaul/game/modules/tome/data/birth/descriptors.lua) 与 [Warrior 示例](../../overhaul/game/modules/tome/data/birth/classes/warrior.lua) | 父类覆盖、档案解锁、出生自动加点、`autoreq`、NPC 生成 |
| 属性收益、点数节奏和加点限制 | [Actor.lua](../../overhaul/game/modules/tome/class/Actor.lua)、[LevelupDialog.lua](../../overhaul/game/modules/tome/dialogs/LevelupDialog.lua)、[worlds.lua](../../overhaul/game/modules/tome/data/birth/worlds.lua) | 角色面板预览、自然上限、升级和装备临时增减、其他战役 |
| 一项天赋、整棵树或资源费用 | [天赋入口](../../overhaul/game/modules/tome/data/talents.lua)、[双手突击示例](../../overhaul/game/modules/tome/data/talents/techniques/2h-assault.lua)、[资源](../../overhaul/game/modules/tome/data/resources.lua) | `info`、`tactical`、学习和退点、预检和扣费、持续天赋清理、AI |
| 基础装备、词缀或掉落范围 | [物品总表](../../overhaul/game/modules/tome/data/general/objects/objects.lua)、[武器词缀](../../overhaul/game/modules/tome/data/general/objects/egos/weapon.lua)、[GameState.lua](../../overhaul/game/modules/tome/class/GameState.lua) | 物品实例和角色加成的区别、材质、随机神器、套装、备用槽 |
| 武器公式和受击 | [Combat.lua](../../overhaul/game/modules/tome/class/interface/Combat.lua)、[Archery.lua](../../overhaul/game/modules/tome/class/interface/Archery.lua)、[伤害类型](../../overhaul/game/modules/tome/data/damage_types.lua)、[ActorLife.lua](../../overhaul/game/modules/tome/class/interface/ActorLife.lua) | 近战与射击顺序、类型转换、多段伤害、减伤、护盾、死亡拦截 |
| 控制与持续伤害 | [状态入口](../../overhaul/game/modules/tome/data/timed_effects.lua)、[物理状态](../../overhaul/game/modules/tome/data/timed_effects/physical.lua) | 施加方的 `canBe`、`apply_power`、状态分类、合并、计时与解除 |
| 更底层的共用机制 | [ActorStats](../../overhaul/game/engines/default/engine/interface/ActorStats.lua)、[ActorTalents](../../overhaul/game/engines/default/engine/interface/ActorTalents.lua)、[ActorInventory](../../overhaul/game/engines/default/engine/interface/ActorInventory.lua)、[Entity](../../overhaul/game/engines/default/engine/Entity.lua) | 先查主模块是否覆盖同名方法。引擎变更还可能影响其他模块 |

### 影响范围和存档

- **职业改动也会改变敌人。** [applyRandomClass · L2045](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L2045) 读取职业属性与树，[其中一条路径 · L2107](../../original/lua-1.7.6/game/modules/tome/class/GameState.lua#L2107) 对普通树和可解锁树都调用 `learnTalentType(tt, true)`，再应用精通修正。[levelupClass · L3540](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3540) 则有独立的自动分配过程。只把玩家出生表的一棵树设为锁定，无法保证随机敌人不会使用它。
- **先追字段，再改默认值。** 已生成的角色会保存点数和天赋，已生成的装备会保存解析后的实例值。修改出生表或掉落模板，先用新角色和新生成物品验收。想改变现有角色时另行设计迁移，检查 [Game:loaded · L434](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L434) 和 [Actor:loaded · L333](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L333)。
- **保持标识稳定。** 改文字优先保留 `short_name`、树 ID、职业内部名称、`define_as` 与效果 ID。重排数字属性或槽位、删除天赋和改写状态表时，同时检查旧档、快捷栏、持续状态以及装备授予的技能。
- **追踪触发来源。** 角色、装备、天赋和效果都能参与回调。先看 [fireTalentCheck · L6201](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6201) 或 [iterCallbacks · L6237](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L6237)，确认调用者如何使用返回值。模块自带 hook 和天赋回调是两套入口。

### 在项目根目录搜索

```powershell
$moduleRoot = 'overhaul/game/modules/tome'
$engineRoot = 'overhaul/game/engines/default/engine'
rg -n 'STUNNING_BLOW_ASSAULT|technique/2hweapon-assault' "$moduleRoot/data/birth" "$moduleRoot/data/talents"
rg -n 'onStatChange|combatPhysicalpower|attackTargetWith|combatGetResist' "$moduleRoot/class"
rg -n 'function _M:(learnTalent|useTalent|setEffect|wearObject)' "$engineRoot/interface" "$moduleRoot/class"
rg -n 'beforeResists|callbackOnTakeDamage|:takeHit\(' "$moduleRoot/data/damage_types.lua"
```

## 改动后怎样验证

| 场景 | 最少记录的输入和结果 |
| --- | --- |
| 建角与升级 | 新档开关自动分配，记录职业、预设天赋、装备、点数和生命。检查 5、10、20、25、34、42、50 等级的点数变化 |
| 学习与穿脱 | 属性恰好达标、差 1、由装备补足各测一次。再测撤销、退点、两件装备授予同一天赋、反复切换武器 |
| 施放和资源 | 取消选敌、全部未命中、正常命中、资源不足、维持再关闭。记录行动能量、费用、回复、冷却和回调次数 |
| 武器与法术 | 固定双方属性与装备，分别测近战、射击、法术。记录命中防御、浮动、护甲、倍率、投射类型、抗性、护盾和生命变化 |
| 状态和死亡 | 测完全免疫、同强度豁免、强度相差 20、重施、净化、过量伤害、召唤物击杀与复活。检查经验和掉落次数 |
| NPC 和存档 | 至少抽查一个能取得所改职业或天赋的敌人。保存带装备、持续天赋、冷却和临时效果的角色，重启后比较，并在效果结束后检查是否残留 |

[Windows 开发与测试](../../README.md) 中的自动测试覆盖启动、建角、行动与存读档。表中的专项战斗用例需随具体改动另测。本次核验范围和数据来源见[算例](05-examples.md)，未改动游戏内容。本文不包含付费扩展、第三方插件和逐个天赋的完整穷举。

[项目约定](../../AGENTS.md) · [源码与许可记录](../../ToME4-1.7.6-notes.md)
