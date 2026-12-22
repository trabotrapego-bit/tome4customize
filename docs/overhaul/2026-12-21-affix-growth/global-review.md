# 全职业共用法杖词条池 · 独立数值复评

**建议本体用同一张 97 系表，每个技能系等概率。** 先按原稀有度参数 15 争夺一个高阶奥术前缀，命中后抽一次技能系，等级与精通各半。物品生成时确定结果，职业、加点、元素调谐、洗点和转交角色均不改变它。把 97 个系分别作为权重 15 的前缀塞进去，会大幅挤占其他前缀。

这项修正改变了[上轮评审](independent-review.md)的获取难度结论。沿用 Iris 的 95 次拾取，指定单系见过率由 **22.61% 降至 4.13%**。4,096 组中，推荐精通范围下只有 **31 组在高峰档装备气系杖，占 0.76%**。这条词缀适合作为偶遇的额外强化。常规通关伤害、资源循环和技能解锁都不应依赖它。

## 共享池如何得到 97 系

按[引擎注册表采样](../../../overhaul/game/modules/tome/class/combat/SpellSurvey.lua)和[技能注册规则](../../../overhaul/game/modules/tome/data/talents.lua)核对。先取本体固定职业出生表中可投入技能点的法术树，含初始锁定与通用树，再补职业进阶独有树。以完整的 `type` 标识去重，按树的 `is_spell` 判定，避免漏掉混合职业。

| 来源 | 不重复的技能树 | 核对依据 |
|---|---:|---|
| 本体 12 个固定职业 | 93 | 共 121 个职业与树的组合。68 树仅一个职业有，22 树由两个职业共享，3 树由三个职业共享 |
| [High Thaumaturgist](../../../overhaul/game/modules/tome/data/talents/uber/mag.lua) | +1 | `spell/thaumaturgy` |
| [Fallen](../../../overhaul/game/modules/tome/data/talents/uber/wil.lua) | +3 | `celestial/darkside`、`celestial/dark-sun`、`celestial/dirge`。进阶时另移除原有三棵天体树，角色同时持有的职业法系仍是七棵 |
| **共用池** | **97** | `spell` 44、`chronomancy` 19、`celestial` 17、`corruption` 14、`cunning` 2、`technique` 1 |

同一棵 `spell/earth` 可由大法师、奥术之刃和岩石守卫学习，只占一份。若按 121 个入口再加四个进阶入口抽签，独有树的主线见过率约 3.22%，三职业共享树约 9.36%。这会让常见法系得到额外权重。反过来，名称接近的 `celestial/sun` 与 `celestial/sunlight` 属于两个不同 ID，保留两份。

注册表有 122 个带法术标记的树 ID。排除 25 个非职业入口后，97 树各有四个五级技能，共 388 个，含 214 主动、88 持续、86 被动。八树没有主动技，其中 `celestial/chants`、`celestial/dirge`、`corruption/reaving-combat` 全是被动。它们可以用技能点学习，应保留。

| 不另占词条的位置 | 数量 | 为什么排除 |
|---|---:|---|
| `chants-chants`、`hymns-hymns`、`dirges`、`manifold`、两个炼金 `-base` | 6 | 由其他技能授予或管理。需测试主树加成是否正确传给[圣歌子技能](../../../overhaul/game/modules/tome/data/talents/celestial/chants.lua)，防止失效或重复 |
| `chronomancy/age-manipulation`、`temporal-archery`、`paradox`，`spell/war-alchemy`、`infusion` | 5 | 依次注册 4、4、0、1、0 个技能，未发现玩家常规学习整树的入口。[悖论任务](../../../overhaul/game/modules/tome/data/quests/paradoxology.lua)把 Ashes to Ashes 配给敌对分身，解锁时空法师也不会授予这棵树。[paradox.lua](../../../overhaul/game/modules/tome/data/talents/chronomancy/paradox.lua)只有注释 |
| 其余种族、傀儡自身、刻印、要塞、物品、异常、怪物与杂项 | 14 | 两棵种族、一棵傀儡、两类刻印、要塞、法术物品、时空异常、四个 `other` 和两个 `horror` 入口 |

[冒险家](../../../overhaul/game/modules/tome/data/birth/classes/adventurer.lua)和[漫游者](../../../overhaul/game/modules/tome/dialogs/WandererSeed.lua)从职业表派生，不能再占一轮权重。[护送奖励](../../../overhaul/game/modules/tome/class/EscortRewards.lua)、[法杖训练](../../../overhaul/game/modules/tome/data/chats/angolwen-staves-store.lua)、[风暴任务](../../../overhaul/game/modules/tome/data/quests/lightning-overload.lua)等提供的法系已在表内。当前随附的 [Possessors](../../../overhaul/game/addons/tome-possessors/data/talents/psionic/psionic.lua) 新增七棵精神树。未加载的 DLC 不计入这 97 棵，启用新内容时需要重新做并集。

## 各职业实际能用多少

以下均采用 **同一条 Iris 拾取路线**。初始开放数只按职业模板计。最后一列为整局见过任一该职业模板树的概率，含锁定树，未考虑实际投入、进阶替换、任务外学及装备选择。它衡量掉落覆盖面，不能直接当穿戴率。

| 职业 | 初始开放 / 模板全部法系 | 其中基础精通 1.0 的树 | 全程见过任一模板法系 |
|---|---:|---:|---:|
| [大法师](../../../overhaul/game/modules/tome/data/birth/classes/mage.lua) | 10 / 16 | 0 | 49.30% |
| 死灵法师 | 10 / 14 | 0 | 44.78% |
| 炼金术师 | 7 / 9 | 0 | 31.68% |
| [时空法师](../../../overhaul/game/modules/tome/data/birth/classes/chronomancer.lua) | 8 / 13 | 0 | 42.37% |
| 时空守卫 | 8 / 12 | 2 | 39.86% |
| [腐化者](../../../overhaul/game/modules/tome/data/birth/classes/corrupted.lua) | 8 / 10 | 0 | 34.52% |
| 收割者 | 7 / 11 | 3 | 37.25% |
| [星月术士](../../../overhaul/game/modules/tome/data/birth/classes/celestial.lua) | 7 / 9 | 0 | 31.68% |
| 太阳骑士 | 4 / 7 | 0 | 25.62% |
| [奥术之刃](../../../overhaul/game/modules/tome/data/birth/classes/warrior.lua) | 7 / 8 | 2 | 28.71% |
| [影舞者](../../../overhaul/game/modules/tome/data/birth/classes/rogue.lua) | 3 / 6 | 4 | 22.40% |
| [岩石守卫](../../../overhaul/game/modules/tome/data/birth/classes/wilder.lua) | 2 / 6 | 0 | 22.40% |

大法师、死灵法师、炼金术师、时空法师、腐化者、星月术士的自动装备规则优先法杖。其他六职需额外看武器条件。奥术之刃的魔法战斗属于法系，双手杖符合双手武器判断。影舞者偏双匕首，收割者部分[攻击](../../../overhaul/game/modules/tome/data/talents/corruptions/scourge.lua)检查双持，岩石守卫有持盾要求。时空守卫会换弓，太阳骑士的双手和盾牌路线也应分测。

三至五阶[法杖基底](../../../overhaul/game/modules/tome/data/general/objects/staves.lua)要求魔法 24、35、48。[短杖](../../../overhaul/game/modules/tome/data/general/objects/egos/staves.lua)本身通常占前缀，试验中 444 件新前缀仅 7 件是短杖，均为随机神器。**指定系且短杖**的整局估计只有 0.020%，该估计样本很少。现阶段无法指望这条词缀同时支撑需要副手的流派。食人魔和[太阳骑士进阶](../../../overhaul/game/modules/tome/data/talents/uber/str.lua)还有[主手持双手武器的例外](../../../overhaul/game/modules/tome/class/Actor.lua)，应额外测双手杖加短杖。

## 装备后的增幅仍取决于技能曲线

满投五点、原精通 1.3，列出有效等级由 6.5 提至 7.8 或 8.25 的结果。法术只计基础值，武器只看技能倍率，均未计暴击、目标防御和其他触发。对受武器限制的技能，这里仅检查公式。

| 技能 | 原值 | 已学技能 +1 | 精通 +0.35 |
|---|---:|---:|---:|
| 大法师 [Lightning](../../../overhaul/game/modules/tome/data/talents/spells/air.lua) 单发均值 | 274.35 | 331.81（+20.95%） | 352.46（+28.47%） |
| 时空法师 [Repulsion Blast](../../../overhaul/game/modules/tome/data/talents/chronomancy/gravity.lua) 首段 | 241.92 | 292.59（+20.95%） | 310.80（+28.47%） |
| 岩石守卫 [Eldritch Blow](../../../overhaul/game/modules/tome/data/talents/spells/eldritch-shield.lua) 武器倍率 | 5.226 | 6.498（+24.34%） | 6.969（+33.36%） |
| 时空守卫 [Arrow Stitching](../../../overhaul/game/modules/tome/data/talents/chronomancy/bow-threading.lua) 单箭武器倍率 | 1.084 | 1.149（+6.02%） | 1.171（+7.99%） |

前两招的[法术公式](../../../overhaul/game/modules/tome/class/interface/Combat.lua)同取低值 20，增长比例一致。当前函数没有使用传入的第四个法强参数。盾击则把法术结果嵌入武器倍率上限，等于 `0.6 + (0.4 + S(L,50,300)/100) × √(L/5)`，其中 S 为[法术换算](../../../overhaul/game/modules/tome/class/combat/CombatScaling.lua)。箭技使用 `0.4 + 0.6 × √(L/5)`，射击时需要弓。

共享技能也存在职业差异。[Soul Rot](../../../overhaul/game/modules/tome/data/talents/corruptions/vim.lua) 同投五点，腐化者精通 1.3，基础伤害由 290.02 升至 350.76（+1）或 372.58（精通 +0.35）。收割者精通 1.0，分别为 224.22、267.57、301.43。低精通职业从精通分支得到的相对增幅更大。该技能的额外暴击率未计。

## 97 系选装复算

| 方案 | 见过气系 | 高峰装备气系 | 全体六行动均伤 P50 | 使用者同杖增益 P50 | 使用者换装净增益 P50 |
|---|---:|---:|---:|---:|---:|
| 前缀占位但关闭效果 | — | — | 641.21 | — | — |
| 旧 16 系，五阶 +0.25～0.35 | 941 | 201（4.91%） | 642.79 | +14.54% | +2.85% |
| 共用 97 系，五阶 +0.30～0.40 | 160 | 37（0.90%） | 641.60 | +15.22% | +4.12% |
| **共用 97 系，五阶 +0.25～0.35** | **160** | **31（0.76%）** | **641.47** | **+14.27%** | **+3.66%** |

同杖增益只关闭最终装备的该前缀，换装净增益允许关掉所有系别前缀后重新选装。推荐范围下，160 组中有 31 组使用气系杖，其中精通 14、等级 17。气系使用者闪电单发净增益中位数 +11.99%，六行动均伤净增益 P90 为 +8.70%。全部 4,096 组仅 39 组的直击有正收益，含另外三棵参与轮换的树。31 个使用样本不足以断言不同池子的单件收益孰高。

## 获取难度调到哪里

建议保留三至五阶双手精通 **+0.15～0.25、+0.20～0.30、+0.25～0.35**，步长 0.01。等级分支仅给已学技能 +1，短杖减半，暂缓 +2。理由是满投和浅投技能实际增幅不同，部分持续技还会跨过技能阈值。稀有度控制遇见次数，无法限制单件的最高收益。

若定位是稀有奖励，我建议先让一局指定系见过率落在 **3%～6%**。按相同拾取预算估算，平均每 17～33 局才有一局能遇到指定系。若希望更多玩家在同一局体验到词条，可单独试验 **8%～10%**。按每组出现前缀的频率同比例放大，平均需要从 4.09 件增至 8.08～10.21 件。恢复旧 16 系的 22.61% 则需约 24.79 件，会大量挤占其他前缀。以上为设计目标和敏感性分析，不能把倍率直接换成稀有度参数。

当前可接受两树之一为 8.09%，四树之一为 15.54%，指定两树分别都见过仅 0.17%。指定一树再指定分支为 2.09%，要求五阶为 2.57%，要求同杖带点伤为 0.28%，后三项分别计算。若在原路线之外额外独立重掷 100 次高峰五阶普通词缀杖，依该组 55/512 的前缀频率估计，指定系见过率增到 14.19%。

## 复验

在项目根运行 `py.exe -3.13 -B overhaul/ai/affix_growth/independent_review.py`。[只读脚本](../../../overhaul/ai/affix_growth/independent_review.py)使用[法杖归档](staff-prefix.tsv.gz)、[配装样本](rolls.tsv.gz)和[拾取预算](budget.csv)。按阶段、材料和品质分组，每组的前缀频率为 p、机会数为 n，接受 k 棵时累计命中率为 `1 − ∏(1 − p × k / 97)ⁿ`。有限样本分层重抽 20,000 次，指定系估计的中间 95% 为 3.63%～4.66%，未涵盖路线差异。

选装沿用原随机调用顺序，索引 0～3 为气系、奥术、风暴和占卜，其余 93 种结果不计入这六次行动。模拟 160/4,096 即 3.91% 见过气系，和按分层样本计算的 4.13% 有抽样差异。仅重算 Iris 零抗单目标直击，未跑其他职业的完整选装、实战、双持、切杖或存读档。文中共享池为拟议规则，正式掉落未改。
