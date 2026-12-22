# 01　从职业选择到角色属性

[返回系统导读](README.md) · [下一章　天赋与资源](02-talents.md)

**要改开局，先定位描述符。要改每级成长，再看 Actor。** 玩家和 NPC 共用大量计算。[Player · L39](../../original/lua-1.7.6/game/modules/tome/class/Player.lua#L39) 与 [NPC · L27](../../original/lua-1.7.6/game/modules/tome/class/NPC.lua#L27) 都继承 [模块 Actor · L47](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L47)，后者组合了引擎的属性、经验、天赋、资源、投射、物品栏、状态接口，以及游戏模块的生命、近战、远程等接口。`self` 通常是当前角色，只有少数分支专属于 `game.player`。

## 1. 选择职业如何得到一个可玩的角色

1. [load.lua · L171](../../original/lua-1.7.6/game/modules/tome/load.lua#L171) 依次装入伤害类型、天赋、状态、资源和属性定义，之后 [注册建角数据 · L239](../../original/lua-1.7.6/game/modules/tome/load.lua#L239)。[descriptors.lua · L367](../../original/lua-1.7.6/game/modules/tome/data/birth/descriptors.lua#L367) 显式载入各世界、种族、性别和职业文件。新增文件时要把它接入加载链。
2. [Game:newGame · L212](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L212) 先建 Player、队伍和 GameState。[建角顺序 · L280](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L280) 为 `base → world → difficulty → permadeath → race → subrace → sex → class → subclass`。[引擎注册表 · L64](../../original/lua-1.7.6/game/engines/default/engine/Birther.lua#L64) 以类型、名称索引描述符。`class` 通常是大类，`subclass` 才是具体职业。
3. [isDescriptorAllowed · L760](../../original/lua-1.7.6/game/modules/tome/dialogs/Birther.lua#L760) 遍历已选描述符的 `descriptor_choices`，优先读候选名，再取 `__ALL__`。`allow` 和 `disallow` 等会改变当前结果，`forbid` 让循环提前结束，另查 `special_check`。[applyingDescriptor · L259](../../original/lua-1.7.6/game/modules/tome/dialogs/Birther.lua#L259) 还依据 `profile.mod.allow_build` 处理有解锁条件的树。新职业在列表中缺失时，先查注册、父类名单、世界及种族限制，再查解锁。
4. [atEnd · L305](../../original/lua-1.7.6/game/modules/tome/dialogs/Birther.lua#L305) 处理自动分配选项。关闭出生自动分配且世界未强制开启时，可退的出生天赋会换为职业或通用点，并调用 `learnPool`。随后由 [Birther:apply · L370](../../original/lua-1.7.6/game/engines/default/engine/Birther.lua#L370) 合并描述符。
5. [进入出生地图 · L310](../../original/lua-1.7.6/game/modules/tome/class/Game.lua#L310) 后执行 `player:resolve()` 和 `player:resolve(nil, true)`，处理延迟生成的装备等。通常弹初始加点界面，随后 `resetToFull → onBirth → birth_done → on_birth_done → ToME:birthDone`。测试脚本用 `no_birth_popup` 跳过初始界面，该开关和第 4 步的自动分配选项相互独立。

### 描述符的合并规则

| 字段 | 写入行为 | 改版时应关注 |
| --- | --- | --- |
| `copy` / `copy_add` | 克隆表，把数组项依次插入角色，再分别用 `table.merge` / `table.mergeAdd` 处理字段 | 前者可设定初值，后者可叠加现有数值。`resolvers.equipbirth{…}` 这类数组项留待解析 |
| `stats` / `inc_stats` | 遍历时按属性累计，最后分别调用 `incStat` / `incIncStat`，设置 `__stats_resolved` | 职业基础点和附加点影响自然加点上限的方式不同。出生天赋的学习回调可能在属性汇总之前执行 |
| `talents_types` | `learnTalentType` 写入已开或锁定，再累加精通修正 | `{true, 0.3}` 开放且通常为 1.3 倍，`{false, 0.3}` 保留修正但锁定。未列出的树与已列出的锁定树要区分 |
| `talents` | 按等级循环 `learnTalent(tid, true)` | 强制学习可绕过普通加点门槛。关闭自动分配时见第 4 步 |
| `experience` / `body` | 经验系数相乘。身体表赋给角色后调用 `initBody` | 前者调整升级经验门槛，后者决定实际存在的装备槽位 |

详见 [复制与叠加 · L377](../../original/lua-1.7.6/game/engines/default/engine/Birther.lua#L377)、[树和天赋 · L408](../../original/lua-1.7.6/game/engines/default/engine/Birther.lua#L408)、[属性汇总 · L439](../../original/lua-1.7.6/game/engines/default/engine/Birther.lua#L439)。普通实体另有 [Actor:resolve · L320](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L320) 在最后一轮按相对默认值的差额补算属性。`__stats_resolved` 防止这一步重复计算。

### 案例　Human / Cornac / Warrior / Berserker

| 来源 | 影响 |
| --- | --- |
| [base · L54](../../original/lua-1.7.6/game/modules/tome/data/birth/descriptors.lua#L54) | 身体槽位、普通玩家全局抗性上限 70、最高等级 50、关闭 NPC 式自动成长抗性与豁免，设置法力成长和提灯等 |
| [Human · L50](../../original/lua-1.7.6/game/modules/tome/data/birth/races/human.lua#L50) | 阵营、三个纹身和初始物品 |
| [Cornac · L173](../../original/lua-1.7.6/game/modules/tome/data/birth/races/human.lua#L173) | `life_rating=10`，出生多 1 类别点、1 职业点、1 通用点，每逢 10 的倍数再加职业和通用点各 1，出生在 Trollmire |
| [Warrior · L22](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L22) | 白名单含 Berserker 等五个子职业，`copy.max_life=120`。改这里影响多个子职业 |
| [Berserker · L63](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L63) | 力量 +5、体质 +3、敏捷 +1。开放双手突击等树，锁定嗜血等树。预设五项天赋各 1 级，[配发双手剑与重甲 · L85](../../original/lua-1.7.6/game/modules/tome/data/birth/classes/warrior.lua#L85)，`life_rating` 另加 3 |

因此初始力量 15、体质 13、敏捷 11。无额外修正时生命上限为 `120 + 3 × 4 = 132`，成长参数为 `10 + 3 = 13`。基础点池来自 [Actor:init · L191](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L191)，自动分配开启且未手动加点时，剩余属性、职业、通用、类别点依次为 `3 / 3 / 2 / 1`。详见[存档对照与战斗算例](05-examples.md)。

## 2. 属性的三种读法

[defineStat 调用 · L183](../../original/lua-1.7.6/game/modules/tome/load.lua#L183) 按 `str, dex, mag, wil, cun, con, lck` 注册。前六项默认 10，幸运默认 50，定义范围均为 1–100。[ActorStats:defineStat · L30](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorStats.lua#L30) 按顺序生成数字 ID、`STAT_STR` 等常量和 `getStr` 等函数。初始化时把短名映射到数字下标。存档中已有这些下标，插入或重排属性要考虑旧档映射。

| 调用 | 含义 |
| --- | --- |
| `getStat("str")` 或 `getStr()` | 先把基础 `stats[id]` 限定在定义区间，叠加 `inc_stats[id]` 后再保底 1。加成可使结果超过 100 |
| `getStat("str", nil, nil, true)` | 忽略 `inc_stats`，用于自然属性上限检查。简写为 `getStr(nil, nil, true)` |
| `getStr(100, true)` | 第二个参数 `raw` 控制缩放后是否保留小数。此处仍包含附加点。传入 `scale` 时按 `值 × scale / 定义最大值` 缩放 |

读法见 [getStat · L123](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorStats.lua#L123)。写入时 [incStat / incIncStat · L81](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorStats.lua#L81) 比较变化前后的有效值并触发 [onStatChange · L4083](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4083)。装备、被动和状态还可经 [addTemporaryValue · L859](../../original/lua-1.7.6/game/engines/default/engine/Entity.lua#L859)、[removeTemporaryValue · L978](../../original/lua-1.7.6/game/engines/default/engine/Entity.lua#L978) 和 [onTemporaryValueChange · L4123](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4123) 触发增减。直接写表可能漏掉生命、资源、回调或 AI 缓存更新。

### 即时更新与按需计算

| 属性 | 变化时更新的字段或事件 | 战斗使用举例 |
| --- | --- | --- |
| 力量 STR | 重新检查负重 | 物理强度、武器 `dammod`、物理豁免 |
| 敏捷 DEX | 每点使 `ignore_direct_crits` 增加 0.3 | 通常用于命中、防御，部分武器按敏捷计伤 |
| 魔法 MAG | 通用回调 | 法术强度、法术豁免，可被特殊武器用作命中属性 |
| 意志 WIL | 每点默认增加法力上限 5、体力上限 2.5、灵能上限 1 | 精神强度、法术与精神豁免 |
| 灵巧 CUN | 通用回调 | 精神强度、暴击率、精神豁免 |
| 体质 CON | 每点默认增加生命上限 4，最低 1。移除旧的治疗系数修正，按 `combatStatLimit("con", 1.5, 0, 0.5)` 重算 | 物理豁免。部分天赋还会把体质引入其他防御 |
| 幸运 LCK | 通用回调。常规加点面板只列前六项 | 以 50 为基准修正命中、防御、暴击与豁免 |

意志和体质的上述系数还可受 `inc_resource_multi` 对应字段修正。所有属性变化最后发出 `callbackOnStatChange`。[面板属性顺序 · L587](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L587) 与注册顺序不同。改属性收益时也检查 [面板收益预览 · L880](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L880)。

## 3. 战斗值怎样从属性得出

以下是普通路径的主要原始项，省略额外天赋、减益、装备特例和预计算覆盖。令 `L = LCK − 50`。需要追查面板差异时先读 Raw/Base，再跟到最终 getter。

| 战斗量 | 缩放前的主要组成 |
| --- | --- |
| [近战命中 · L1362](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1362) | `4 + combat_atk + 战斗精准训练 + 武器及弹药 atk + 0.4L + (DEX − 10)`。武器标志、灵能战斗和回调可替换最后一项 |
| [防御 · L1232](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1232) | `max(0, combat_def + 0.7 × (DEX − 10) + 0.4L)`，继续应用倍率和附加值 |
| [物理强度 · L1717](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1717) | `combat_dam + STR + 武器训练提供的强度 + 其他加值`，基础结果保底 0 |
| [法术强度 · L1779](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1779) | `combat_spellpower + MAG + 其他加值`，还有乘区和状态分支 |
| [精神强度 · L2104](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2104) | `combat_mindpower + 0.7 × WIL + 0.4 × CUN + 其他加值` |
| [物理豁免 · L2193](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2193)、[法术豁免 · L2228](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2228)、[精神豁免 · L2263](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2263) | 各自 `combat_*resist + 0.35 × (属性甲 + 属性乙 + 0.5L) + 其他加值`。属性对依次是 CON/STR、MAG/WIL、CUN/WIL |
| [物理暴击 · L1445](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1445)、[法术暴击 · L1887](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1887) | 两者都含 `0.3 × (CUN − 10) + 0.3L` 及对应暴击字段。物理另读武器 `physcrit`，法术有基础 1。暴击率单独计算 |

命中、防御、三种强度及豁免常用 [rescaleCombatStats · L1477](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1477)。默认按有效值每 20 点换档，原始值区间 `0–20 / 20–60 / 60–120 / 120–200` 每增加 1 点有效值分别需要 1 / 2 / 3 / 4 点原始值，最后向下取整。例如原始强度 50 得 35，80 得 46。[rescaleDamage · L1467](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1467) 则对正数做 `dam^1.04`，调用位置见[战斗章](04-combat.md)。物理豁免用于状态对抗，物理伤害抗性另从 `resists` 取得。

## 4. 升级和加点是两段逻辑

[经验曲线 · L193](../../original/lua-1.7.6/game/modules/tome/load.lua#L193) 配合 [getExpChart / gainExp · L85](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorLevel.lua#L85)。到达下一级所需的经验乘以 `exp_mod`，循环中先提升等级、扣经验，再调用 [Actor:levelup · L3937](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3937)。普通战役按角色的 `max_level` 限制。[resolveLevelTalents · L3901](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3901) 先处理指定等级自动学习与 `auto_classes`。

| 普通玩家到达的等级 | 当次新增，未计种族和世界特例 |
| --- | --- |
| 一般等级 | 属性 `stats_per_level + getRankStatAdjust()`，默认玩家为 3。职业 1、通用 1 |
| 5 的倍数 | 改为职业 2、通用 0 |
| 10、20、34 | 另加类别点 1 |
| 25、42 | 另加绝技点 `unused_prodigies` 1 |
| 50 | 在上述规则之上另加属性 10、职业 3、通用 3 |

- [玩家初始化 · L72](../../original/lua-1.7.6/game/modules/tome/class/Player.lua#L72) 默认 `rank=3`、`fixed_rating=true`，没有随机抽取生命成长参数的步骤。[每级生命增量 · L4020](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L4020) 仍经过 [getRankLifeAdjust · L1851](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L1851)，该阶级为 `max(1, life_rating × (1.1 + 新等级 / 40))`。示例角色升 2 级时由这里增加 `13 × 1.15 = 14.95`，未计新加的体质。随后增加资源上限、回满、执行自动加点与 `callbackOnLevelup`。
- [手动加点 · L259](../../original/lua-1.7.6/game/modules/tome/dialogs/LevelupDialog.lua#L259) 在加 1 **之前** 检查未用点、自然值是否已达到 `level × 1.4 + 20`、`60 + max(0, level − 50)` 或属性定义上限。整数自然值遇到小数阈值可以再加到向上取整。只改 `defineStat` 里的 100 不足以改变 60 这一限制。
- [无限地下城 · L138](../../original/lua-1.7.6/game/modules/tome/data/birth/worlds.lua#L138) 通过 `no_points_on_levelup` 重写发点，并可解除等级上限。[NPC 的 levelupClass · L3540](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3540) 读取同一套职业描述符，[合并职业树 · L3611](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3611) 后还有独立分配流程。修改树、需求和等级曲线时检查稀有怪、固定 Boss 和其他战役。

[下一章　天赋与资源](02-talents.md)
