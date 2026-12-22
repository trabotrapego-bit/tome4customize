# 04　从一次行动到扣血、状态和死亡

[系统导读](README.md) · [装备](03-equipment.md) · [带数值的案例](05-examples.md)

一次施放可以触发多次攻击，每次攻击又能拆出多种伤害。排查数值时先确定要记录的是哪一步。下文描述基础游戏 1.7.6 的常规路径，未列尽逐天赋特例。

## 1. 三条入口在哪里汇合

| 入口 | 攻击前半段 | 进入伤害类型之前 |
| --- | --- | --- |
| 近战普攻 | [bumpInto · L32](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L32) 遇到敌对目标通常调用 [T_ATTACK · L36](../../original/lua-1.7.6/game/modules/tome/data/talents/misc/misc.lua#L36)，检查投射与替代攻击后进入 [attackTarget · L93](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L93) | 按主手、副手或徒手调用 [attackTargetWith · L380](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L380)。普通近战先浮动、再护甲、再暴击和倍率 |
| 射击 | [archeryAcquireTargets · L71](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L71) 处理射具、目标、弹药和能量，[archeryShoot · L675](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L675) 创建投射物 | 落点走 [archery_projectile · L297](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L297)。普通射击先护甲、再浮动、再暴击和倍率 |
| 法术与其他投射 | 天赋自己的 `action` 决定伤害、是否暴击以及目标形状 | [project · L41](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorProject.lua#L41) 可直接按格处理，[projectile · L406](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorProject.lua#L406) 走飞行过程。典型法术直接提交伤害类型，不自动执行武器命中、护甲和物理暴击 |

常见汇合点为 `DamageType:get(类型).projector(src, x, y, type, dam, state)`。[类型注册 · L57](../../original/lua-1.7.6/game/engines/default/engine/DamageType.lua#L57) 允许自定义 projector，未指定时使用默认实现。某些类型只处理状态，另一些类型把伤害拆开，或委托 [defaultProjector · L48](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L48)。代码也可以直接调用 `takeHit`，此时要查调用者已做了哪些减免。

### 能量由谁扣

普攻 [no_energy="fake" · L39](../../original/lua-1.7.6/game/modules/tome/data/talents/misc/misc.lua#L39) 让普通天赋后处理跳过行动扣费，由 [attackTarget · L240](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L240) 按攻击速度扣能量。若外层天赋自己付费，常见做法是调用带 `noenergy` 的 `attackTarget` 或直接使用 `attackTargetWith`。后者返回 `speed, hitted, dam`，不自动扣整次行动的能量，但 [武器自身 use_resources · L384](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L384) 仍可能消耗资源，甚至回退到徒手。射击看 [params.no_energy · L288](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L288)。写连击时应明确谁负责一次行动费、谁负责每击费用。

## 2. 近战基础伤害如何组成

先读 [combatDamage · L1687](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1687)。令 `W` 为传入的武器战斗表，`D` 为可选的伤害来源表，近战通常取 `D=W`，射击常取弹药。

| 符号 | 计算 |
| --- | --- |
| P | [combatPhysicalpower(nil,W) · L1759](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1759)，包括力量、`combat_dam`、武器训练等并经过战斗值缩放 |
| S | 对 [getDammod(D) · L1648](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1648) 的各项求 `Σ(有效属性 × 权重)`，加额外权重贡献，再执行 `rescaleCombatStats(总和, 45, 1/3)`。这里使用专用分段参数 |
| B | [combatDamagePower · L1708](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1708) 的常规式为 `1 + 0.5 × (√(max(1,D.dam)/10) − 1)` |
| M | `1 + combatTrainingPercentInc(W)`。[训练映射 · L1152](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1152) 看 `talented`，多个候选由 [combatGetTraining · L1186](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1186) 选已知且优先级最高的一个 |
| 基础伤害 | `rescaleDamage(0.3 × (P + S) × B × M)`，正数做 1.04 次幂。显式 `force_dam` 可覆盖此值 |

例如 [Weapons Mastery · L177](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/combat-training.lua#L177) 同时给 P 的原始值加 30、给 M 增加 `√(有效等级 / 5) / 1.5`。增加力量可能同时影响 P 和 S。匕首的属性替换、灵能武器和特殊天赋还会改 `dammod`。单改物品面板上的 `dam` 与同比例改整次伤害的结果差别很大。

## 3. 命中、防御、护甲与暴击

1. **准备本击。** [选择伤害类型 · L397](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L397)，一般沿用传参、武器定义或物理。读取命中、防御、基础伤害、APR 和护甲。[attackerBonuses · L449](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L449) 和 `callbackOnMeleeAttackBonuses` 可以修改这组数据。普通副手从 [getOffHandMult · L1844](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1844) 的 0.5 起算，具体天赋和装备可改写。
2. **是否击中。** [近战判定 · L505](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L505) 先看能否挡开攻击（`repelled`）以及独立闪避，再看自动命中或 `checkHit` 与可见性条件。[checkHit · L337](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L337) 先把双方负值修到 0，计算 `ceil(50 + 2.5 × (atk − def))`，按传参限制，默认 0–100，然后随机。相等为 50%，高 10 点为 75%。隐藏、盲斗、独立闪避等会改变最终结果。文件另有 `checkHitOld`，追查具体调用时应核对名字。
3. **浮动和护甲。** [近战浮动 · L515](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L515) 用 `rng.range(dam, dam × combatDamageRange(W))`，锤类命中收益、招架偏转、匕首 APR 等可介入。[beforeArmor · L560](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L560) 后，令 A 为 `max(0, 目标护甲 − 穿甲 APR)`，H 为 `clamp(护甲硬度/100, 0, 1)`，d 为当前伤害。护甲后为 `max(d × H − A, 0) + d × (1 − H)`，即最多扣掉 `min(d × H, A)`。硬度控制有多少伤害可被护甲挡下。
4. **暴击和天赋倍率。** [无偏转时 · L574](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L574) 调 [physicalCrit · L1939](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1939)，考虑暴击率、受击方减暴击等，基础暴击倍率 1.5，加暴击伤害修正。[剑类 · L1991](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1991) 的命中优势通常每点给 0.004 暴击倍率，最高加 0.4，另看 [accuracy_effect_scale · L367](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L367)。再乘天赋倍率，处理反击、种类加伤等。法术和精神分别有 [spellCrit · L2012](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2012) 和 [mindCrit · L2061](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2061)，由各自天赋选择调用。
5. **提交伤害并触发附带效果。** [属性转换 · L612](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L612) 将转换出的各份伤害和剩余主伤害分别投射。[目标收到命中或未命中回调 · L643](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L643)，[attackTargetHitProcs · L707](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L707) 还处理 [附加投射 · L756](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L756)、[触发天赋 · L795](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L795)、[武器特殊效果 · L981](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L981)、[攻击方回调 · L1146](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L1146) 等。部分触发用 `turn_procs` 限次，部分要求目标仍存活。[递归攻击 · L685](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L685) 又可能增加攻击次数。

**调试注意**　[近战调用 projector · L628](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L628) 时没有用返回值替换局部 `dam`。[attackTargetWith 的第三返回值 · L703](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L703) 与 `attackTarget` 汇总的 `totaldam` 都不能直接当作目标损失的生命。`hitted=true` 也可能伴随护盾完全吸收。

### 射击的特殊点

[弹药数量 · L220](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L220) 在获取射击目标阶段就可能减少。[命中时 · L315](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L315) 读 `combatAttackRanged(weapon, ammo)`、`combatDefenseRanged()`，以 `combatDamage(weapon, nil, ammo)` 组合射具训练和弹药伤害，APR 加入射具修正。[先按护甲公式减伤 · L340](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L340)，随后按弹药浮动，[暴击和倍率 · L377](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L377) 还会读射具 `dam_mult` 等，最后 [投射剩余主伤害 · L441](../../original/lua-1.7.6/game/modules/tome/class/interface/Archery.lua#L441)。调整近战 `attackTargetWith` 中的公式不会自动更新这里。

## 4. 伤害类型、抗性和减伤顺序

[PHYSICAL · L764](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L764) 和 [FIRE · L789](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L789) 都有自定义入口，会走默认投射器。下表按默认路径的执行顺序排列，早退、伤害转移和特殊状态能改变后续流程。

| 顺序 | 处理位置 | 关键变量或影响 |
| --- | --- | --- |
| 1 | [投射状态 · L23](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L23)、[转换 · L48](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L48)、[地图目标 · L123](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L123) | `state` 可携带暴击信息。`useImplicitCrit` 从来源的 `turn_procs` 取得并清理隐式暴击。`ignore_direct_crits` 可减掉暴击额外部分 |
| 2 | [DamageProjector:base · L157](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L157) 至 [伤害增加 · L213](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L213) | 难度、眩晕等输出惩罚、特定防护，之后进入 `combatGetDamageIncrease` 等加成。普通 `inc_damage.all` 与具体类型加算，[应用合计 · L289](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L289) |
| 3 | [beforeResists · L311](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L311) | `callbackOnTakeDamageBeforeResists` 能改 `dam` 或中止。[亲和治疗量 · L326](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L326) 此时按抗性前伤害计算并暂存 |
| 4 | [来源分类抗性 · L333](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L333) → [类型抗性与穿透 · L353](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L353) → [自身伤害抗性 · L378](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L378) | 来源种类取匹配最高项并受上限约束。`resists_self` 仅自身伤害。`initial_dam` 在这几步**之后**才记录 |
| 5 | [特殊吸收与格挡 · L388](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L388)、[固定减伤 · L441](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L441)、[单次伤害上限 · L519](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L519) | `flat_damage_armor` 是固定减免，`flat_damage_cap` 按最大生命百分比封顶。与武器阶段的护甲分别结算 |
| 6 | [DamageProjector:final · L533](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L533) | `callbackOnTakeDamage` 仍可调整，随后还有 `resists.absolute`，再进入 [takeHit · L553](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L553) |
| 7 | [亲和治疗兑现 · L608](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L608) | 在受击处理后对尚未死亡的目标调用 `heal`。先前算出的治疗量还受实际治疗规则影响 |

**普通类型抗性公式**　见 [combatGetResist · L2310](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2310) 和 [combatGetResistPen · L2325](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L2325)。下式以百分数为单位，省略强制替换抗性、取最高穿透等特殊分支。

`a = min(全抗 / 100, 1)`，`b = min(该类型抗性 / 100, 1)`。合并抗性 `R = clamp(100 × (1 − (1−a) × (1−b)), −100, 全局上限 + 类型上限修正)`。普通穿透 getter 将全局与该类型相加，常规上限 70。投射器还处理无视抗性等额外来源并把穿透 p 限制到 0–100。只有 `R > 0` 才取 `R × (1 − p/100)`。负抗不会被穿透削弱。有效抗性达到 100 时归零，达到 −100 时伤害翻倍。

例子中，基础火伤 100、全增伤 10%、火增伤 10%，先得 120。全抗 20%、火抗 30% 合并为 44%，25% 穿透把正抗性降至 33%，抗性后为 80.4。若另有固定减伤 5，则剩 75.4。假设火焰亲和 10%，暂存的治疗量为 12，目标活下来才有机会获得治疗。

## 5. 扣血和死亡归属

- [Actor:takeHit · L3055](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3055) 进入战斗状态，通知状态和持续天赋的 `damage_feedback`，调用 [模块 ActorLife:takeHit · L41](../../original/lua-1.7.6/game/modules/tome/class/interface/ActorLife.lua#L41)。后者先交给 [Actor:onTakeHit · L2387](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L2387)，检查无敌以及大量特殊防御，包括 [转移盾 · L2512](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L2512)、[时间盾 · L2530](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L2530)、[伤害护盾与护盾穿透 · L2549](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L2549)。临近末尾还有 [callbackOnHit 与 Actor:takeHit hook · L3013](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3013)。
- 返回值非正时不扣血。`cant_die` 可以限制这次扣血。之后执行 `self.life = self.life - value`，按 `life <= die_at` 判断濒死。[oktodie · L26](../../original/lua-1.7.6/game/modules/tome/class/interface/ActorLife.lua#L26) 依次有 Cauterize、`callbackOnDie`、来源 `on_kill` 等拦截点，最后才调用具体角色的 `die`。外层返回前向来源发送 `callbackOnDealDamage`，包含受击处理后的值、死亡标志与 `death_note`。
- [Player:die · L825](../../original/lua-1.7.6/game/modules/tome/class/Player.lua#L825) 进入 [队伍死亡流程 · L26](../../original/lua-1.7.6/game/modules/tome/class/interface/PartyDeath.lua#L26)，[NPC:die · L340](../../original/lua-1.7.6/game/modules/tome/class/NPC.lua#L340) 另有 NPC 分支。共用 [Actor:die · L3149](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3149) 涉及复活、`callbackOnDeath`、经 [resolveSource 归属经验 · L3203](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3203)、[掉落 · L3230](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3230)、[callbackOnKill · L3484](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L3484)。召唤物的伤害来源与最终获经验者可能不同。改击杀奖励时要防止复活和召唤物重复奖励。

要度量一击的影响，同时记录投射前伤害、抗性后 `initial_dam`、`takeHit` 的第二返回值、护盾变化、生命前后值和是否触发治疗。多段伤害、过量伤害与复活都会使这几项不同。

## 6. 控制效果有独立的判定链

以 [Stunning Blow · L42](../../original/lua-1.7.6/game/modules/tome/data/talents/techniques/2h-assault.lua#L42) 的每一击为例。

1. 先命中，调用 [canBe("stun") · L7599](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7599)。[StatusTypes · L7556](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7556) 把常见控制类别映射到 `*_immune`，例如 `stun_immune=0.5` 通常表示 50% 免疫。这里是天赋显式检查，写新天赋时要检查调用者是否已经执行。
2. 通过后调用 [setEffect · L117](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTemporaryEffects.lua#L117)，提交 `EFF_STUNNED`、基础时长和 `apply_power=攻击者物理强度`。[默认豁免映射 · L7632](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7632) 按效果 `physical / magical / mental` 选择对应豁免，`apply_save` 可覆盖。没有提交 `apply_power` 时通常跳过这段强度对抗。
3. [on_set_temporary_effect · L7651](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7651) 以**目标豁免作第一参数**调用 `checkHit(save, apply_power, 0, 95)`。同时计算 `基础时长 × (1 − (save − apply_power)/20)`，小数部分按概率进一，限制在 `min_dur` 与原时长之间。默认最低 0。对负面效果，时长归零会拒绝施加。时长为正时还要过 [跨阶效果、effectSave hook 和豁免结果 · L7680](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7680)，随后再处理减时、状态免疫、难度和回调。
4. [跨阶效果 · L295](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L295) 按物理、法术、精神分别对应 `OFFBALANCE / SPELLSHOCKED / BRAINLOCKED`。[实际的 getTierDiff · L325](../../original/lua-1.7.6/game/modules/tome/class/interface/Combat.lua#L325) 先将双方分别按每 20 点划阶，最低第 1 阶，再取非负阶差。源码稍后另一个同名实现位于块注释内。跨阶调用在最终拒绝原效果之前，不能只靠主效果是否出现推断。
5. 已有同名效果时 [优先 on_merge · L135](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTemporaryEffects.lua#L135)，否则移除重建，[常规重施保留较长时长 · L7753](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7753)。[加入和移除 · L7757](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L7757) 对应注册、注销回调。[timedEffects · L78](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTemporaryEffects.lua#L78) 推进 `on_timeout` 和持续时间，[removeEffect · L189](../../original/lua-1.7.6/game/engines/default/engine/interface/ActorTemporaryEffects.lua#L189) 清理并执行 `deactivate`。

[STUNNED · L480](../../original/lua-1.7.6/game/modules/tome/data/timed_effects/physical.lua#L480) 会写入 `stunned`、`movement_speed=-0.5` 的修正和 `half_talents_cooldown`，随机让至多 3 个符合条件的主动天赋进入 1 回合冷却。[默认投射器 · L176](../../original/lua-1.7.6/game/modules/tome/data/damage_types.lua#L176) 使眩晕来源伤害减半，[actBase · L651](../../original/lua-1.7.6/game/modules/tome/class/Actor.lua#L651) 使冷却通常每轮只减 0.5。若要改眩晕的伤害惩罚，需要同时检查状态定义和消费该标志的代码。

[继续阅读存档及数值算例](05-examples.md)
