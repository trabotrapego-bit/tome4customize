# Overhaul 战斗与单位面板

本分支基于 ToME 1.7.6，战斗存档标记为 `poe2-v2`。用 [Play-Overhaul.cmd](../../Play-Overhaul.cmd) 启动，新角色写入 `.win/play-poe2-v2/home/`。保留原版 `.win/play/home/` 和一期 `.win/play-poe2-v1/home/`。带旧标记或缺标记的角色不能在此规则下继续，启动器不做迁移。运行中的旧进程需要退出并重新启动才能加载 Lua 更改。

## 玩的时候看哪里

- 悬停可见敌人，查看生命、护盾、抗性、附着、状态和维持技能。主动选择攻击技能进入瞄准时才出现[伤害预测](screens/tips/alt/aim-range.png)。条内数值按所有已知段命中估算，暴击率达到 100% 才按暴击计算。护盾先吸收，斜纹表示伤害浮动，亮色表示预计至少扣除的数值。松开 Alt 可收起详情，取消瞄准后预测消失。
- 震慑等控制的附着进度统一使用[图标、名称和百分比](screens/tips/alt/ailments.png)。图标边框顺时针填充，极小进度显示为 `<1%`。摘要中每栏各占一行，放不下的条目显示折叠数量。按住 `Alt` 查看完整抗性、免疫、护甲、闪避、回复、速度和状态明细。
- `C` 查看自己，`Shift+C` 查看鼠标或准星下的可见单位，找不到可见目标时回到自己。用 Tab 切换分页，滑轮或 PgUp、PgDn 翻页。悬停条目可读提示，防御页蓝色数值可点击输入模拟条件。
- 在总览页悬停增益、减益或维持天赋，按住 `Alt` 查看完整说明。长提示展开时，滚轮和翻页键只滚动提示正文。详见[悬浮窗操作与实机图](tooltips.md)。
- 总览列出属性、生命、资源、速度、状态和战斗摘要。目标总览还显示玩家对该目标的单击估算。进攻页左列选择攻击，点开计算摘要可看转换、增伤和倍率。防御页列出实际抗性、上限、溢出以及不同来袭伤害下的护甲收益。天赋页保留排序，可查看下一等级。装备页保留纸娃娃、武器组检查与物品详情，括号表示与上次查看时的数值差。切换展示的武器组不会自动装备该组。
- 选择游戏选项中的“逐击计算日志”可以打开或关闭追踪。默认关闭。日志在 `.win/play-poe2-v2/te4_log.txt`，按 `[OVERHAUL]` 搜索。记录包括源和目标、命中、点伤、换算、暴击、减伤、异常、控制和可追溯的临时属性来源。长时间开启会增大日志。测试用的 `[OH TEST]` 和 `[OH BALANCE]` 只写入独立测试目录。

## 战斗数据流

规则参考用户选定的 [PoE 2 1.0.0](https://www.pathofexile.com/forum/view-thread/4023062)、[伤害顺序](https://mobalytics.gg/poe-2/guides/damage-defence-calc-order)和[转换机制](https://poe2db.tw/us/Damage_Conversion)。下面的单位换算、回合数和适配参数由本项目定义。

| 源码入口 | 维护内容 |
| --- | --- |
| [CombatScaling](../../overhaul/game/modules/tome/class/combat/CombatScaling.lua) | 版本、武器曲线、技能等级、攻防值、暴击倍率、调试追踪 |
| [HitCalculator](../../overhaul/game/modules/tome/class/combat/HitCalculator.lua) | 距离惩罚、命中率、共享闪避熵与暴击确认 |
| [DamageCalculator](../../overhaul/game/modules/tome/class/combat/DamageCalculator.lua) | 同一套预览及实战的分量、转换、增伤、抗性、物理减伤 |
| [AilmentSystem](../../overhaul/game/modules/tome/class/combat/AilmentSystem.lua) | 减伤前快照、持续实例、控制阈值、衰减和保护 |
| [CombatPreview](../../overhaul/game/modules/tome/class/combat/CombatPreview.lua) 和 [CombatStats](../../overhaul/game/modules/tome/class/combat/CombatStats.lua) | 技能资料、最小和最大伤害、期望、单位当前数值和可见性 |
| [UnitTooltip](../../overhaul/game/modules/tome/class/combat/UnitTooltip.lua)、[CombatBar](../../overhaul/game/modules/tome/class/combat/CombatBar.lua)、[CombatSheet](../../overhaul/game/modules/tome/class/combat/CombatSheet.lua) | 悬停卡、SDL 矩形条与角色面板 |
| [近战](../../overhaul/game/modules/tome/class/interface/Combat.lua)、[射击](../../overhaul/game/modules/tome/class/interface/Archery.lua)、[投影器](../../overhaul/game/modules/tome/data/damage_types.lua) | 执行命中检定和随机取值，保留游戏回调、格挡、护盾、生命扣除和死亡归属 |

武器用物品基础点数和区间，远程用弹药，发射器提供词条，盾击使用盾牌的攻击数据。以 14 点武器为基准，换算系数 1.3234。物品数值在 14 到 24 间线性增加至额外 9%，随后到 60 降回 0%。怪物天生攻击换算为 1.04。徒手保留等级保底。武器训练使用天赋显式比例。通用技能成长从有效天赋等级取值，1.3、3.9 级的参考强度为 30、58.6，之后每级加 8。三种面板强度与豁免专用于异常和控制。治疗、护盾和增益使用有效天赋等级曲线及显式词条。

物理、法术、精神三种强度和对应的三种豁免，以及命中和防御（闪避值的基础）共八项，统一采用[阶梯递减](../../overhaul/game/modules/tome/class/interface/Combat.lua#L1380)。前 20 点有效值每点消耗 1 点原始值，此后每 20 点有效值升一档，每点所需原始值依次为 2、3、4 点，以此类推。折算结果向下取整。近战、远程的命中和防御都先折算，再换算成准确值和闪避值。

玩家的近距离准确值为 `4 × (折算后命中 + 5 + 0.45 × 等级)`，闪避值为 `8 × (折算后防御 + 5 + 0.45 × 等级)`。怪物准确换算另乘 0.55，10 级以后每级基数增长 0.18。玩家攻击两格以内无惩罚，到九格准确值剩 10%。命中百分比取整并限于 5 到 100。玩家一侧使用 `1.25A / (A + 0.3E)`，怪物使用 `1 − 0.95E / (E + 4A)`。防守者共享熵，四个基础回合无可闪避攻击后重新随机。可闪避暴击独立确认。玩家、普通怪物、玩家召唤物的基础暴击倍率为 2、1.3、1.7。参考[准确](https://mobalytics.gg/poe-2/guides/accuracy)、[闪避](https://mobalytics.gg/poe-2/guides/evasion)及 [PoB2 常量](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Data/Misc.lua)。

各类型先合并基础和附加点伤，依次执行技能转换与装备转换。每一阶段以输入快照为准，总转换超过 100% 时按比例缩放，额外获得单独计算。按最终类型加算增加与降低，再独立乘算更多与更少，计入暴击和承伤类型转移。普通物理击中的有效护甲为 `max(0, 原护甲 − APR) × 12 × 硬度 / 30`，减伤为 `护甲 / (护甲 + 10 × 物理击中)`，玩家侧上限 90%，怪物 75%。全抗加对应抗性，通常上限 75%，最高 90%。穿透按百分点扣至零，已有负抗保持。一次分量结算之后再施加控制，避免同一击的感电提高后续分量伤害。

## 开发示例

在游戏模块中可以这样验证纯计算。数值为百分点，`effectiveness`、`flatScale`、`crit` 用倍率。

```lua
local D = require "mod.class.combat.DamageCalculator"
local hit = D.preview{
    base = {PHYSICAL=100},
    convert = {PHYSICAL={FIRE=50}},
    inc = {PHYSICAL=100, FIRE=50},
}
assert(hit.total == 175)
```

`source.inc_damage` 为已有加算，`damage_more={20,10}` 产生 1.32 倍，负数表示更少。新增点伤可用 `added_damage` 或 `added_spell_damage`。技能与装备支持 `damage_conversion` 和 `damage_gain`，防守方支持 `damage_taken_as`。这些字段形如 `{PHYSICAL={FIRE=50}}`。技能的 `base_crit`与 `damage_effectiveness` 控制基础暴击和附加点伤效用。触电等异常由投影器标记决定。使用 `D.preview` 查看 `steps`、`detail`、`raw`、`parts` 及 `total`。实战的 `D.resolve` 有提交回调，预览不会调用它。

[炼金炸弹](../../overhaul/game/modules/tome/class/combat/AlchemistBomb.lua)按原版将技能参考强度与宝石阶级常数 20、35、50、65、70 取平均。用一阶伤害作基础，当前阶级与一阶的比值作为独立 MORE，通过单次投影的 `state.oh_more` 传给 `c.more`。精通 1.3、投入 5 点时，阶级 MORE 依次为 0%、12.08%、24.22%、36.39%、40.46%。宝石威力、炸弹投掷的地形奖励独立相乘。烈性炸弹每次消耗两枚，只用一次阶级倍率。额外溅射不继承这些 MORE。充能对应的元素伤害增加来自 `inc_damage`，进入 INC。详见[50 级与原版倍率对照](2026-12-21-affix-growth/spell-balance.md)。

[法杖调谐](2026-12-21-affix-growth/poe2-v2-staff-themes.md)通过 `wielder.staff_attunement_more` 按转换后的伤害类型提供独立增伤（MORE）。普通白杖一至五阶分别提供 15%、20%、25%、30%、35%，主题内每种伤害均享受全额加成。双持时同类加成相加后乘一次。其他伤害增加词条仍计入 INC。“高级的”让所有已学法术等级 +1。魔法箭每次从当前主题等概率抽取一种属性。技能 H 与参考强度保持不变，法强继续用于异常和控制。

### 召唤物的独立增伤

[伤害结算与预览](../../overhaul/game/modules/tome/class/combat/DamageCalculator.lua)在伤害转换后，沿 `summoner` 逐级读取当前的全局独立增伤、对应类型的独立增伤和法杖调谐。每名召唤者贡献一次。所有正向倍率再与召唤物自身的倍率相乘。玩家、怪物和永久伙伴使用相同规则。更换装备或重新调谐会影响已有召唤物接下来的伤害。

- 只共享角色身上的增伤，字段为 `damage_more`、`more_by_type` 和 `staff_attunement_more`。武器、弹药、技能或单次攻击专属倍率，负向修正、眩晕、虚弱等状态均留在原角色。已按命中伤害确定数值的流血、点燃等效果不会再乘一次。
- [复制自身的分身](../../overhaul/game/modules/tome/class/Actor.lua)沿用创建时已经复制的装备和加成，跳过原身这一层。复制别人的单位后仍可获得实际召唤者的增伤。多层召唤遇到重复角色时停止。
- [骷髅的普通增伤](../../overhaul/game/modules/tome/data/talents/spells/spells.lua)仍在召唤时复制。不死光环依旧用最高一系的加算增伤计算额外全伤。独立增伤不参与这两步。

例如骷髅有 30% 物理加算增伤，主人持五阶死灵法杖，100 点物理伤害减伤前为 100 × 1.30 × 1.35 = 175.5。主人切到不含物理的元素主题后变为 130。攻击面板展开计算后，右侧的“召唤者增伤”已计入总倍率。

### 异常和控制

| 类型 | 每基础回合原始伤害 | 持续 |
| --- | --- | --- |
| 点燃 | 减伤前火焰的 20% | 5 回合 |
| 流血 | 减伤前物理的 30%，移动或加剧时翻倍 | 玩家及玩家召唤物 5 回合，怪物 8 回合 |
| 中毒 | 减伤前物理与自然之和的 20%，造成自然伤害 | 4 回合 |

这些数值是成功施加后的基础值。仅带标记的伤害能够累积异常。点燃、流血和中毒使用触发击的减伤前快照。快照持续伤害不重复击中加成，不暴击，跳过普通护甲和击中穿透。相同类型保存独立剩余时间，最强实例生效，较强的结束后较弱的可以接替。`extra_ailment_stacks` 提高生效上限。感电提高 20% 承受伤害，触电单独累积并打断行动。参考[版本异常资料](https://poe2db.tw/us/Version_1.0.0)。

[二期异常规则](ailments-v2.md)以技能体系决定强度，以原版状态标签决定豁免。强度等于豁免时附着率为 50%，每点差值改变 2.5 个百分点，上下限为 100% 和 0%。每次有效命中获得等同于附着率的进度，并有同样的几率额外获得 100 个百分点。免疫折减本次总量，进度满 100% 触发一次并清零。允许跨阶的状态按单次实际附着超过 100% 的部分计算，每满 50 个百分点附加 1 回合。此前的累积不增加跨阶时长。连续三个基础回合无新增进度，从第四回合起每回合衰减 10 个百分点。

## 新增技能和验证

[profiles.py](../../tools/windows/profiles.py) 从静态参数提取预览曲线。修改天赋后运行 `py.exe -3.13 -B tools/windows/profiles.py`，再用 `--check` 校验。特殊技能优先在天赋上写 `combat_profile` 或在 CombatPreview 中明确建模，添加实测断言。静态表不执行技能，无法推演所有自定义 Lua 分支、二次投射、随机回调或第三方插件。当前覆盖范围见[测试报告](validation-v2.md)。
