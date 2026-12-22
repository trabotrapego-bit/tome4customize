# 悬浮窗操作与实机图

用 [Play-Overhaul.cmd](../../Play-Overhaul.cmd) 启动。把鼠标放到地图单位、技能、状态、背包或商店物品上查看摘要。**按住 Alt 展开详情，松开收起**。按住时换目标会从新目标详情的开头显示。

## 快捷键

| 操作 | 效果 |
| --- | --- |
| 左 Alt 或右 Alt | 按住展开当前提示。切换窗口后按实际按键状态刷新 |
| `Ctrl` | 按住比较可穿戴物品与对应装备位，优先展示主要变化。括号内为差值，绿表示有利，红表示不利 |
| `Ctrl + Alt` | 展开完整装备对比。松开 Ctrl 继续查看单件装备详情，松开 Alt 保留主要差值 |
| `Alt + 左键` | 与单独左键相同。瞄准时确认施法，右键仍取消 |
| 鼠标滚轮 | 详情出现细滚动条时，每格移动三行。一排图标算一行，分隔线不计行数 |
| `PgUp` / `PgDn` | 详情溢出时上下翻一页，标题和操作栏留在原处 |
| `Shift + L` / `Ctrl + Shift + L` | 地图和装备背包沿用原有的锁定键与比较锁定键。再按一次解除 |

短提示和收起的摘要把翻页操作交给当前界面。已经展开的长提示滚到顶或底时，继续滚动不会带动背后的列表。地图沿用底角避让，背包和商店沿用列表两侧的锚点。调整字体缩放、切换详情或换目标后会重新计算尺寸。

## 看什么

**伤害预览**　普通悬停仅显示当前生命和护盾。主动选定攻击技能瞄准敌人时，[技能名、命中率和暴击率](screens/tips/alt/aim-range.png)显示在血条上方。切换技能会更新结果，取消瞄准后隐藏。无敌、超出射程或没有可用伤害曲线时不显示扣血色块。

血条中的数字是当前生命、最大生命和预计损失。深红表示预计保留的生命，亮橙表示最低损失，橙色斜纹表示浮动部分，深灰表示已经损失的生命。最低伤害达到致死线时提示「预计击杀」，只有最高伤害能击杀时提示[「可能击杀」](screens/tips/alt/aim-lethal.png)。蓝色护盾条同样显示预计消耗。

预测假定全部命中。暴击率达到 100% 时才计入暴击伤害。各段先计算抗性、护甲和减伤，再共用同一组护盾余额。两段各 40～60 点、普通护盾剩余 30 点时，生命预计减少 50～90 点。地面持续技能显示单次作用，条件技能标明基础段。随机格挡、概率转移和特殊防御可能改变结果。

瞄准时按 `Shift+C` 查看[目标的附着率、单次附着量、下次命中触发率、保底次数与跨阶时长](screens/tips/ailment-even.png)。悬停数值查看[计算规则](ailments-v2.md)。

**抗性**　摘要优先列出技能伤害涉及的类型，其次显示负抗性与较高的抗性。按住 Alt 后显示完整抗性、免疫、护甲、闪避、回复和速度。

**附着**　震慑、冻结、触电等全部使用图标，进度从图标顶部沿边框顺时针填充。图标旁显示名称和百分比。低于 1% 时显示 `<1%`，归零后隐藏。参看[简中多行示例](screens/tips/alt/ailments.png)与[英文多行示例](screens/tips/alt/ailments-en.png)。

**状态与维持**　[自己](screens/tips/alt/buff-self.png)和[敌人](screens/tips/alt/buff-enemy.png)使用相同的分栏。绿框为增益，红框为减益，剩余回合包含当前回合。金框维持技能单独成行。附着、状态和维持各占一行，按当前字号与条目宽度折叠。`+N` 表示本栏另有 N 项，按住 Alt [展开全部](screens/tips/alt/buff-detail.png)。

| 场景 | 摘要 | 详情 |
| --- | --- | --- |
| [敌人和脚下地形](screens/tips/alt/map-stack.png) | 等级、距离、生命、护盾、抗性及三栏图标 | [护甲、闪避、回复、速度、完整抗性、免疫、附着和地形信息](screens/tips/alt/unit-detail.png) |
| [瞄准技能](screens/tips/alt/hover-skill.png)与[自身资源](screens/tips/alt/self.png) | 瞄准时用当前技能，自己和友军优先显示资源与状态 | 沿用当前战斗预览，列出攻防、资源和状态详情 |
| [同格掉落](screens/tips/alt/floor.png) | 可见物品逐件分组，显示名称、重点属性和件数 | 按组滚动查看各件物品。视野外沿用原有记忆和鉴定限制 |
| [陷阱、投射物](screens/tips/alt/hazards.png) | 已知的触发方式、探测与解除难度、来源、方向和距离 | [原始说明及已知的误伤信息](screens/tips/alt/hazards-detail.png) |
| [背包](screens/tips/alt/inventory.png)与[商店](screens/tips/alt/store.png) | 名称和列表使用同一品质色。显示类型、需求、基础属性和主要词条 | [锁定后的完整属性和说明](screens/tips/alt/locked.png) |
| [装备比较](screens/tips/alt/compare.png) | 优先基础击中、护甲、闪避、命中、暴击、生命、抗性等 | [全部可比较属性与使用效果](screens/tips/alt/compare-detail.png) |
| [技能](screens/tips/alt/skill.png) | 等级、消耗、范围、冷却、主要效果与可用的伤害预览 | [完整机制、成长与倍率](screens/tips/alt/skill-detail.png)。原有升级界面提供的等级比较仍在详情中 |
| [角色面板状态](screens/tips/alt/status-hover.png) | 名称、类别、剩余回合和主要作用 | [完整状态说明](screens/tips/alt/status-detail.png)，有记录时附豁免与持续时间修正 |
| [HUD](screens/tips/alt/hud.png)、[日志关联单位](screens/tips/alt/log.png) | 资源说明和关联单位分组 | 原提示中的完整说明 |

[125% 字体下的伤害区间](screens/tips/alt/aim-scaled.png) · [英文 Classic 伤害区间](screens/tips/alt/aim-range-en.png) · [英文 Classic 装备比较](screens/tips/alt/compare-en.png) · [英文 Minimalist 状态](screens/tips/alt/status-en.png) · [125% 字体与长词](screens/tips/alt/scaled.png) · [手动翻页后的固定栏](screens/tips/alt/scroll.png)

以上都是引擎截图。测试角色、同格掉落、商店库存、陷阱和长文由独立测试场景准备，未向正式游戏添加对应道具或商店。测试方式与覆盖范围见[验证报告](validation-v2.md)。

## 字体与发布

- 视觉层次参考 [PoE2 字体与颜色资料](https://github.com/rajtik76/poe2-toolkit/issues/40)。[Theme.lua](../../overhaul/game/modules/tome/class/tooltip/Theme.lua) 单独配置字体与颜色。100% 下英文标题用 Fontin Small Caps 22，正文用 Regular 17，数值 18。中文标题用 Noto Sans CJK SC Medium 20，正文用 Regular 16，辅助说明 14。字号跟随游戏字体缩放。双边框、角饰、分隔线和槽体由代码绘制。
- 本机使用 Jos Buivenga 的 [Fontin 作者页](https://www.exljbris.com/fontin.html) 提供的 Windows TrueType 字体。重新配置开发机时，可把原始 `Fontin-Regular.ttf` 和 `Fontin-SmallCaps.ttf` 放在本地 `.win/cache/tooltip/`，再运行 [Build-Overhaul.cmd](../../Build-Overhaul.cmd)。[构建脚本](../../tools/windows/build.py) 将存在的字型嵌入 Windows 程序资源，运行时从内存读取。依据[作者的免费字体许可](https://www.exljbris.com/eula.html)，发布时仅使用程序嵌入，排除下载包、缓存及独立 TTF 文件。
- [Noto CJK 简中 OTF](https://github.com/notofonts/noto-cjk/tree/main/Sans/OTF/SimplifiedChinese) 随模块放在 `data/font/tooltip/`。保留同目录的 [SIL Open Font License 1.1](../../overhaul/game/modules/tome/data/font/tooltip/LICENSE.txt)。
- 启动不下载字体。缺少英文字型时使用 Droid Serif，缺少中文字型时使用文泉驿微米黑。单个缺字还会尝试另一种语言和当前 HUD 字体，仍缺失时显示问号。
