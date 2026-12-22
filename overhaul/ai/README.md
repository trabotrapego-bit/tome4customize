# ToME 4 · 原版高速 AI 版

夜间运行的报告、每小时快照、停测条件和使用验证结果的方法见[持续优化说明](OVERNIGHT.md)。

这里维护的是基于工作区原版 1.7.6 的独立分支。游戏主循环仍按原版能量、速度、NPC、投射物和状态结算。普通远征使用一个游戏进程，数据库和网页在另一个进程工作。可选的[双进程试跑](FORESIGHT.md)支持对危险动作先试后执行、自动切换候选和桌面回放。

## 在本机开始

要接着已有实战玩，可以双击 [Play-Expedition.cmd](Play-Expedition.cmd)。按时间倒序列出各批次，回车查看最新回放，负数查看对应的早期回放，正数选择角色。第一次启动会校验存档并复制到独立的 `.win/ai/resume-…` 目录。下次选同一份存档会继续上次的副本。副本也开启本地全解锁。新进度各自记录，归档战局和旧档保持原样。

1. 双击 [Play-AI.cmd](Play-AI.cmd)。默认使用本地全解锁档。已有同档监控进程时会打开它的网页。第一次构建需要仓库已准备好的 Windows GCC、Ninja、UCRT64 和 Python 3.13。
2. 选择继续角色、手动建角、弓箭手预设、随机建角、等待指挥建角或只读回顾。游戏和中文网页会一起启动。保留启动窗口，使用游戏菜单或指挥端保存退出。只读回顾用 Ctrl+C 关闭。
3. 默认网页地址为 [127.0.0.1:17641](http://127.0.0.1:17641/)。若端口已被另一局占用，双击启动器会选择空闲端口，命令行请带上实际端口，例如 `--port 17642`。加载中的窗口需要等待原版数据和图形资源载入。网页能暂停、单步、继续上一批、切换画面、手动接管和存档。没有上一批时单步为原版等待一回合。恢复自动指挥需重新发出批次命令。
4. 原版进度档和原有 Voyager 角色请使用 [Play-Progression.cmd](Play-Progression.cmd)，或在命令行加 `--profile play`。只读回顾可以在不运行游戏的情况下查看该档战局。

### 让角色自己往前打

1. 建角或读档后，在网页总览、地图或 AI 状态页点「清理当前区域」。角色会在本机执行职业战术、探索、拾取、按策略加点换装、处理可识别的宝箱、存档和下楼。跑完可到达的普通楼层后停下。封印区、未知事件和危险目标需要另作决定。
2. 点「规划路线」，从已知入口选一项加入队列，也可以每行填一个原版英文入口名，最多 12 站。匹配不唯一时用完整名称。可以选择清完、清完后返回世界地图或只抵达最后一站。召回或换区可能完成后才停下，继续前检查面板中的当前位置与剩余行程。没有可用召回手段时会停下。
3. 点「暂停」可中断自动指令。单步操作的是游戏的一次行动。「继续」只恢复引擎中的上一批指令。要继续跨区远征，请重新确认路线并点执行。点「手动接管」会暂停并显示原版游戏窗口。处理对话或战斗后，可切回高速模式。更换存档后旧网页指令失效。
4. 远征结束或暂停后点回放，按角色、区域、事件或文字定位交战、对话、升级、装备与存档回执。回放保存到 `.win/ai/<档案>/expeditions/<战局>/FIELD.html`，可以复制 HTML 离线查看。暂停到下次发令的间隔列入连续总时长。网页不会自动把未知间隔标成模型思考。

预设战术覆盖弓箭手、狂战士、炼金术士、大法师和死灵法师。其他职业可用「战术」页配置职业规则，或在游戏内手操并用命令调用已学技能。组合合法性由原版判断。可识别的护送报酬按各职业 `dialogs.escortStats` 顺序挑选明确的正属性加成。

#### 预先指定对话分支

可以在下次发令前，把指定职业的对话计划放入当前战局的 `campaign/orders.json`。桌面远征的战局目录为 `.win/ai/<档案>/expeditions/<战局>/`，命令行远征使用指定的批次或角色目录。已有指令时合并 `dialogs` 中的字段并保留原有的战斗配置。重新读入时校验 `subclass` 和选项格式。

[死灵法师示例](examples/crypt-front.json) 会在隐秘营地第三层询问 Blood Master，再选择攻击奴隶贩子。此分支需要主动配置。确认攻击前要求生命至少 97%，且能看到至少一个自有召唤物。使用别的职业时按原版子职业名称和战术要求单独配置。

每个 `dialogs.answers` 条目填写说话者 `speaker`、区分大小写的对话原文片段 `prompt`、去掉字母编号后的全部菜单文字 `choices`、选项原文 `answer`。可限制 `area`、`minLife` 和 `minSummons`。按显示顺序精确比对菜单，通过后才读取本次选项编号。同一角色的对话内容变化、选项增减或多条匹配都会暂停。生命低于 92%、有可见敌人、负面状态、缺氧或超重时也会暂停。选中内容记入远征历史。

远征默认向下推进。若记录始于零回合、零行动、一级且出生地在深层，会在该区寻找向上一层的楼梯。可以在职业配置顶层加 `{"travel":{"directions":{"blighted-ruins":"up"}}}` 指定区域方向，`down` 指定向下。跨区入口按可见名称选择。遇到任务或转化箱遮挡楼梯时重新观察对话，停止处理未知选择。

手动遇到巡逻队时可在游戏或桌面面板选择迎战或跳过。自动脚本默认跳过，移除与角色接触的那一支巡逻队，不触发击杀、掉落或奖励。可以通过 [travel.patrol](TACTICS.md#巡逻队) 指定队名或要求询问。

回放的「实际进图到离开」包含同一层的暂停、跨段调试和重载时间。「每段内的楼层耗时」用于定位某一段执行。首清与至换区均从同一起点累计，至换区也可能是主动撤回。没有连续计时记录的旧档不能据此证明零介入。

指定路线时可把中途支线名称排在所属区域后。例如先填 `Daikara`，下一行填 `Temporal Rift`。角色在当层清完、处理可识别宝箱并保存后，优先走匹配的跨区楼梯。准确名称优先，多个候选时暂停。后续普通楼层会记入回访清单。不可逆的入口确认仍需单独选择。

[楼梯剧情示例](examples/rift-stairs.json) 使用 `onStairs`。只在刚使用楼梯、仍在指定层、满血、没有可见敌人且恰好只有一项回答时参与匹配。与一般对话相同，会检查超重、缺氧和负面状态。原版标为不可移除且持续整个区域的环境效果在这类单选剧情中单列。控制、伤害等临时负面状态仍会拦截。一次楼梯动作最多自动回答一次，不会重复使用楼梯。

同档策略对照结束后可执行 `py -3.13 -B overhaul/ai/defense_metrics.py <批次>`。该命令只读每个独立测试数据库，按游戏版本、初始公开状态、策略、对话和存档指纹汇总为 `defense-results.json`，分开保留未配对样本。不把提前中断的短用时计为清图提速。

归档数据库中的 `field_movements` 提供有请求位置及实际落点的战术和显式指令记录。按 `result` 查询 `arrived`、`blocked` 或 `deviated`，用 `session` 和 `seq` 关联 `events`。未提供实际位置的技能不计入。桌面回放也可搜索「未能移位」和「射线受地形阻挡」。

### 全解锁范围

[Lazy Unlocker 1.7.6](https://te4.org/games/addons/tome/lazy_unlocker) 由 Bobby 发布。AI 版读取已核验的 66 项离线解锁标记，并从本机 1.7.6 的解锁表和建角描述符补全骷髅、食尸鬼、构装体和符文魔像。启动时在独立的 `play-all` 档内写入原版 `allow_build.profile`，首次变动前保存 `before-unlock.profile`。已审核的标记在 [lazy_unlocker.json](lazy_unlocker.json)，运行时无需联网或执行第三方脚本。

- 三个原版战役、五档难度、11 个子种族和 28 个具名子职业可供组合。符文魔像是原版隐藏项，只能选无职业。石卫等选项继续依照原版种族条件显示。
- 也开放初始转化箱、可解锁天赋分支、进阶职业与外观的档案条件。实际学习仍需满足等级、属性、职业等条件。战局任务、胜利和成就仍需实际获得。未安装的扩展包和账号权益不在此范围。
- 为其他独立 AI 档主动启用时可用 `AI.cmd start --profile new-world --name Explorer --unlock-all`。默认 `play-all` 与历史 `play` 完全分开，自定义档未传此参数时按原有进度运行。全解锁会影响开局物品和任务，做性能对照时两边应使用同一模式。
- 复核时对全新建角画面运行 `py.exe -3.13 -B overhaul/ai/verify_unlocks.py --port 17641`。脚本会依次预览组合，停在弓箭手预选画面，结果写入 `.win/ai/unlock-report.json`。

常用命令在项目根目录的 PowerShell 里执行。启动游戏占用一个终端，在另一个终端发送命令。下例只在收到指令时推进。

```powershell
.\overhaul\ai\AI.cmd load --profile play --name Voyager --browser
```

```powershell
.\overhaul\ai\AI.cmd observe
.\overhaul\ai\AI.cmd inspect map=true
.\overhaul\ai\AI.cmd wait timeout=5
.\overhaul\ai\AI.cmd save --wait
.\overhaul\ai\AI.cmd quit
```

需要新档时，给每个角色使用不同的启动名。可用 2 到 40 个英文字母、数字、短横线、下划线。命令行建角经由原版创建界面，解锁进度取自当前 AI 档案目录。手动建角保留原版界面。不同启动名可以共享同一离线档案内的解锁。

```powershell
.\overhaul\ai\AI.cmd start --name TrialAA --browser
```

```powershell
.\overhaul\ai\AI.cmd birth-options
.\overhaul\ai\AI.cmd birth-options race=Human subrace=Cornac
.\overhaul\ai\AI.cmd create --preset archer --save-preset CornacBow --wait
```

也可用 `create random=true`、`create --preset CornacBow`，或按选项指定 `world`、`difficulty`、`permadeath`、`race`、`subrace`、`class`、`subclass`、`sex`。选择不同的战役或种族后可再次查询可用组合。弓箭手预设为 Age of Ascendancy（内部名 Maj'Eyal） / Normal / Human / Cornac / Warrior / Archer / Female / Local Unlimited。Local Unlimited 在允许的战役中使用原版无限生命和自由洗点标志。复活仍要经过原版死亡选择流程。其他死亡模式沿用原版规则。用户未限定性别，验收选用了女性。

## 指挥和通信

游戏离线运行，不会主动请求云端 Codex，不需要 API 密钥，也不会把战局发到外部。Codex 可以在这个工作区调用指挥端。网页负责观察和操作，不会自行唤醒 Codex。没有指挥端在线时，游戏在需要选择的地方等候。

每批只需下达一次策略。游戏每次可行动时重新判断走位、技能、资源和危险。弓箭手、狂战士、炼金术士已随附普通遭遇和首领规则，战斗中不需要 Codex 每几步确认。需要手动接管首领时传入 `boss=false`，也可指定 `bossSteps`、`rareSteps`、`eliteSteps` 限制行动数。没有匹配方案的职业默认见首领暂停，稀有敌人 6 次、精英 18 次后复核。配置见 [战术编排指南](TACTICS.md)。

| 指令 | 用法 |
|---|---|
| `observe map=true` | 返回当前阶段、控制版本、生命、公开消息、可见单位、地图格与已见兴趣点 |
| `inspect x=15 y=12` | 查看角色、装备、资源、已知天赋树、冷却、任务，以及该格能看见的单位 |
| `growth` | 只读查看可用点数、职业加点预案、同槽装备增减与需判断的候选。支持增量查询和一次执行多项操作 |
| `act move dir=6` | 按原版数字键盘方向攻击或移动，等待可用 `act wait` |
| `act skill skill=T_SHOOT x=15 y=12` | 使用已学技能，目标必须可见。以自己为目标可传 `self=true` |
| `act pickup`、`act wear index=4` | 使用背包序号。也可用 `use`、`drop`、`takeoff`、`keep`。穿戴栏用 `inven` 选择，建议附 `expect` 校验物品名，转化箱保留操作必须校验 |
| `act stairs` | 使用所在格的楼梯或区域入口 |
| `act choose index=1`、`act button index=2` | 对话选项、弹窗按钮均以实际返回的 index 为准。关闭可用 `act key key=EXIT` |
| `explore limit=1000 --wait` | 原版自动探索，附带本地战斗、回复与拾取。首次见敌即停可加 `stopEnemy=true` |
| `run task=floor limit=10000 --wait` | 探索本层可达区域，路过出口继续。只在原版探索没有目标时返回 `floor-clear`，需要交互时用下面的 Mission 命令处理预设选择 |
| `run task=walk x=20 y=7 --wait` | 在已知区域中按原版寻路移动。遇到变化会提前停下，需要复核坐标 |
| `run task=fight --wait` | 按职业预案交战到视野内威胁解除或安全中断，可用 `focus` 指定敌人名 |
| `run task=rest --wait` | 按原版休息，到达恢复要求或遇到中断就停 |
| `run task=wait limit=100 stopEnemy=true --wait` | 连续等待，开启见敌中止。无 `stopEnemy` 的等待会消耗回合 |
| `pause`、`step`、`resume` | 暂停、单步、继续最近批次。新的手动动作会废弃旧批次 |
| `manual`、`show value=true` | 停止批次并交回操作，或在批次中恢复绘制。用 `show value=false` 恢复高速 |
| `record value=false` | 暂停时关闭后续事件采集，用 `record value=true` 恢复。正常游玩默认开启 |
| `note status=revisit note=chest` | 为当前楼层写回访备注。再次写入将替换该层备注 |
| `save --wait`、`quit` | 玩家可行动时存档或存档退出。切换角色先退出，再用 `load --name` 载入 |
| `history --browser` | 只读查看已保存的战局，使用不同 `--port` 可以和游戏服务共存 |

对外控制服务只绑定回环地址，使用每次启动生成的随机令牌。游戏进程通过 Windows 命名管道与服务交换结构化数据。没有执行任意 Lua 的指令。每个会改变状态的请求可附带 `rev`，过期请求被拒绝。未传时由主机以接收时的当前版本填充。自动化使用前一次观察返回的版本。超时后先重新观察，避免重复动作。暂停允许跨版本执行。

可直接调用 Python 客户端发送嵌套参数。以下为示例，默认不会执行。

```python
import sys
sys.path.insert(0, "overhaul/ai")
from ai import call
s = call("observe")
if s["phase"] == "ready" and not s["visible"]:
    job = call("run", rev=s["rev"], task="sequence",
               steps=[{"verb": "wait"}, {"verb": "wait"}], limit=2)
    print(call("wait", rev=job["rev"], timeout=10))
```

`act` 的 `level` 动作接受 `stats`、`talents`、`trees` 和 `unlearn` 数组，调用原版升级对话校验。传入的是尝试顺序，实际生效情况以之后的 `inspect` 为准。技能优先级可通过 `run` 的 `priority` 数组指定。没有职业策略时遇到不确定的机制会停下。多阶段技能、特殊对话、复杂任务和路线仍需指挥端或手动接管。

[mission.py](mission.py) 只调用玩家公开接口。它能查看已见出口、指定方向前进、调用清层策略、按配置加点，以及列出转化箱装备参考评分。装备得分适合在同类之间比较。清层默认不会替用户确认转化装备或打开密封门。自动探索到达出口也不代表楼层已全清。

```powershell
.\overhaul\ai\Mission.cmd status
.\overhaul\ai\Mission.cmd chest --policy archer
.\overhaul\ai\Mission.cmd clear --levels 1 --policy archer --allocate
.\overhaul\ai\Mission.cmd fight
```

### 减少养成时的 Codex 往返

狂战士的默认加点在起步技能后继续学习快速恢复、新陈代谢、法术护盾、不屈意志、厚皮和死亡之舞。其他职业可以在自己的配置中设置 `growth.fillRareSlots`，例如 `["HANDS","FEET","BELT"]`。仅当部位为空、原版允许穿戴、已鉴定且可比较的收益达到标准时才自动穿上这类稀有护甲。特殊功能、未知收益、属性损失及超出疲劳限制的物品仍留待检查。稀有物品不会因此成为旧装自动转化的候选。

远征中若虚弱疾病或复合疾病降低力量导致超重，AI 会先检查可用的瞬发粉碎痛苦符文。施放后核对行动数、疾病、负重与上限。若仍超重则停下。解病回执可在回放的换装与转化筛选中查看。

保持 AI 服务运行。PowerShell 示例的前三条只查看，后两条分别演示执行一次养成和边清图边养成。实际穿戴请选本次返回的 `ref`。

```powershell
$g = .\overhaul\ai\AI.cmd growth | ConvertFrom-Json
.\overhaul\ai\AI.cmd growth "since=$($g.ticket)"
.\overhaul\ai\AI.cmd growth full=true
.\overhaul\ai\AI.cmd growth op=apply allocate=true equip=true
.\overhaul\ai\Mission.cmd clear --levels 2 --seconds 10 --develop
```

- 要让 Codex 指定装备，可在第一次预览后直接发 `AI.cmd growth op=apply "wear=[14,15]" "ticket=$($g.ticket)"`。可同时带 `allocate=true`，与 `equip=true` 互斥的是 `wear`。使用同一次预览的编号和票据。每批最多 12 件，不接受同槽冲突。物品编号只在本次游戏进程内有效。
- `since` 用于比较，返回变化的候选和从摘要消失的编号 `removed`，无变化时有 `unchanged`。保留最新的 `ticket`。服务保留最近 32 份预览或执行结果。过期的 `since` 自动返回完整摘要。执行时传入 `ticket` 可阻止旧决定被复用，失效时重新预览。按编号换装必须带票据。
- `next` 是优先尝试的项目。原版升级对话负责校验。执行结果中的 `allocated`、`worn`、`points`、`spentActions` 分别给出实际加点、穿戴、余点和消耗的行动。未满足条件的点数保留。换装逐件走原版规则，重新定位背包物品并校验原装备。出现敌人、低血量、意外弹窗或暂停时停止，已完成的动作保留。直接使用 `growth` 时无需加 `--wait`。
- 加 `--develop` 后，清图脚本在安全的批次边界和清层时处理养成。穿戴会消耗游戏时间，因此操作后再确认清场。每层共用同一个时间预算。一次命令可跨多层，遇到未配置的选择仍会停下。仅在本机控制服务和游戏之间交换每次动作的状态，Codex 可等整批回执。

默认按子职业读取 [policies](policies) 下的 `level`、`weights` 和可选 `growth`。可用 `growth policy=archer` 或 `Mission.cmd clear --policy archer --develop` 指定同职业的方案。没有配置的职业可预览并按编号选择物品。自动换装只处理已鉴定、满足需求的单槽普通或带词缀装备。默认在头、披风、身体、手、脚、腰、项链中选择。武器体系切换、戒指、特殊效果及有属性取舍的物品留给指挥端。默认摘要会筛选，`full=true` 展开背包和转化箱内所有带装备栏的已鉴定候选。不会自动卖出、丢弃或确认转化。

例如，在职业配置的顶层加入以下字段，将自动更换范围收窄到头、披风和脚，每次最多穿两件，要求评分至少提升 4，疲劳值不增加。

```json
{"growth":{"slots":["HEAD","CLOAK","FEET"],"minGain":4,"maxWear":2,"maxFatigueIncrease":0}}
```

### 换装模拟器

炼金术士预设允许将满足保护条件的普通备用法杖交给傀儡，配置在 `policies/alchemist.json` 的 `supplies.partyReserve`。开启 `recoverCapacity` 后，超重时也会比较队友携带的扩容装备。角色停稳、生命至少 92%、没有可见敌人并通过养成安全检查时，才会尝试取回能够消除超重的装备。按原版切换控制和转交，还原主角控制后重新检查穿戴条件与负重。转交和穿戴分开记账。监控与回放可以查看队友负重变化。

回放的首清、清后存档、进入下一层或换区分别从同一入场时刻累计。段内 Codex 等待是发送与回传时间扣掉可测工具和人工时间后的估算。跨段暂停计入真实入场至完成耗时，无法从中分离的开发和分析时间单列。双进程试跑与固定种子对照见 [双进程指令与同步检查](FORESIGHT.md)。

打开监控网页的「装备记录」。角色停稳后可从「换装模拟器」选择背包或转化盒中已鉴定、满足穿戴条件的装备。戒指栏未满时按原版顺序填空，满了会分别显示替换第几槽和对应旧物。左侧查看背包、身上、快捷栏、转化盒的重量，以及保留旧装和允许转化时的预期负重。右侧只列变化项。下拉筛选「只看换装后转化」可核实旧物、新物、金币和负重。试穿不会更换装备，也不消费游戏行动。

```powershell
py.exe -3.13 -B overhaul/ai/ai.py simulate
py.exe -3.13 -B overhaul/ai/ai.py simulate ref=23 rev=10 recycleReplaced=false
py.exe -3.13 -B overhaul/ai/ai.py simulate compact=true
py.exe -3.13 -B overhaul/ai/ai.py simulate compact=true overweightOnly=true
```

第二行的 `ref` 和 `rev` 请换成当前返回的物品编号和状态版本。结果 `items` 中每件物品独立与当前装备比较，`changes` 使用 `[换前, 换后]`。角色面板包含基础属性、生命与资源、速度、攻击、豁免、护甲和有效抗性等，`mod.*` 是穿戴加成，`item.*` 是装备本身的战斗参数。同一件装备可能同时改变加成和最终面板，请勿重复相加。多件连换时每次都按实际穿戴结果重新计算。只看单件时可以直接请求 `ref` 缩短回复。除原始加成外，同步计算各伤害类型的增伤、穿透、抗性上限、伤害亲和、固定减伤，以及侦测、移动耗时和副手速度等。

给 Codex 看整批数据可用 `compact=true`。同部位的共同变化只写一次，合并 `shared[slot].changes` 和候选的 `changes` 即可读到前后值。此外，`after` 中每个键的换前值取自顶层 `before`。`load` 是预计 [负重, 上限]，超重才附带 `overBy`。可回收时另列 `keep` 和 `retire`。加上 `overweightOnly=true` 后只返回超重选项，`checked` 仍记录全部检查数，空列表表示没有预测到超重。请求只读，省略的静态预测不能代替实际穿戴后复核。

远征可下发单次 `{"op":"refit","ref":19,"name":"Vargh Redemption","position":1}`，物品编号、名称和位置均以当前会话的模拟结果为准。重新检查安全状态、票据和预计负重后才会执行，保留旧物。此命令支持单槽和空戒指位。已占满的戒指位仅提供逐槽试穿，不主动替换。

`forecast` 的 `before / beforeMax` 是当前负重与上限，`keep` 是保留旧物时的负重，`retire` 为满足严格转化规则时的负重，不能自动转化时为 `null`。`load / maxLoad` 按实际策略预计，`overBy` 是超过上限的量。穿上背包中的物品通常不增加负重，穿上转化盒物品则恢复计重。原版上限为 `floor(70 + 力量 × 1.8 + 额外负重上限)`。卸下力量加成也可能超重。

养成和远征会先选可安全换上的升级。目标仍会超重时，在执行该次穿戴前返回 `predicted-overload` 和一份 `overload` 摘要，未选择的普通候选不会请求 Codex 逐件确认。战斗风险和其他中断条件照常有效。穿戴后复核实际负重，回执 `actual` 记录结果，`deviations` 标记可比面板的预测偏差。手动 `act wear` 仍由操作者负责。

试穿使用隔离的临时属性表和原版面板公式。它不执行套装联动、物品触发或自定义装备脚本，`conditional` 标记检测到的这类条件，动态效果以战斗实测为准。无法生成完整面板时返回 `partial`，`delta.*` 仅表示物品修正的差值。未鉴定或穿戴条件不足的物品不参与自动试穿。没有把虚拟伤害当成实际命中后的扣血。

在桌面回放里选「换装与转化」，可搜「生命上限」等中文名或原始字段。归档数据库的 `field_stat_changes` 每行是一件实穿装备的一项预测。按 `session`、`ordinal`、`step`、`part` 识别同一次试穿，`after_action` 是对应指令结束时的行动号。`actual_if_different` 只记录可复核面板的偏差，空值不能证明触发效果已验证。原始加成和最终属性不能相加。

```sql
SELECT session, after_action, equipment, attribute, before_value, predicted_value,
       delta, actual_if_different, actual_load, actual_limit
FROM field_stat_changes
WHERE attribute IN ('max_life', 'max_stamina', 'resist.COLD', 'maxLoad')
ORDER BY session, ordinal, step, part, attribute
```

### 远征中的铭刻与物品

踩到符合条件的新物品时，原版自动拾取会将其放入转化盒，暂时免负重。主动拾取、已穿过和选择保留的物品可能留在普通背包。换层会结算仍在盒里的物品，重要装备请先保留。

自带原版转化箱时，养成指令在穿戴成功后重新读取背包，确认旧物与新物的编号、名称和槽位，再调用原版「立即转化」。金币和负重立即结算。只处理同类型、已鉴定、普通或带普通词缀且属性全面被替代的旧武器与护甲。新装备必须有可比较的提升。保留有属性取舍、稀有、神器、任务、套装、标记、特殊功能或呼吸能力的旧物。临时水下换装禁用这一步。原版手动穿戴和单独的 `act wear` 不会自动转化。

同样适用于刚换下的普通无词缀箭袋、弹袋。必须匹配弓或投石索，命中加成类型一致，新袋现有弹药不少于旧袋的满容量，容量、伤害、破甲等没有下降且有实际提升。单纯装满弹药不算提升。快速切换栏、背包里的备用弹药和上次存档已卸下的旧装备不会被这条规则扫走。

- 职业配置可写 `{"growth":{"recycleReplaced":false}}`，单次 `growth apply` 也能传 `recycleReplaced=false`。转化不可逆。结果中的 `worn` 会标出 `recycled`、`loadFreed` 和 `gold`。在网页「装备记录」和离线回放中可核对每次换装。
- 解锁标记只在原版允许的建角阶段发放转化箱。没有箱子的既有角色仍需在游戏中取得。狂战士的 `supplies.stash` 在超重时可按名单把不使用的低阶普通武器和多余普通护甲放在当前格，背包复查后逐件操作。在「装备记录」中查看位置。暂存的物品留在原版地图上，需要自行回收，地图变化可能使其丢失。删除 `stash` 配置可禁用。若没有足够合适的物品则停下。

启用弓箭手的默认远征策略后，安全清场时会用已鉴定的背包物品升级治疗或恢复纹身。要求同类恢复量至少提高 10% 且冷却不变长。达到 10 级、已开狙击分支并有额外类别点时，可按原版对话消耗 1 点开槽铭刻粉碎痛苦。可在 `policies/archer.json` 的 `supplies.inscriptions` 中修改，删除该段即可关闭。远征换层时会处理转化箱，按负重和职业策略保留物品，其余交给游戏转化。直接执行 `growth` 仅操作本次指定的加点和装备。

### 单层清图

在已载入的副本入口执行 `Mission.cmd clear`。弓箭手会自动读取 [archer.json](policies/archer.json)。`--allocate` 只启用预设加点，`--develop` 同时启用加点和自动换装，省略两者时保持手动养成。游戏内完成移动、普通拾取、恢复和战斗。指挥脚本只在批次边界读取状态，按照战术文件的 `floors` 处理指定区域、楼层和标题的弹窗。目前只配置了巨魔沼泽第 4 层移开松动巨石。首次拾取回归之杖和转化箱时可关闭已知的单按钮说明。遇到未配置的任务选择、装备转化或宝箱仍会停下。

查看返回值的 `floors`。每个完成的楼层包含本次指令的耗时、动作数、已知格数变化和 `under10s`。默认每层最多 10 秒，超时返回 `time-limit`，不会自动重试或进入下一层。中断时查看 `reason`、`dialog` 和 `paths`。再次下令的时间单独计算。清完指原版自动探索已无可达目标、没有当前可见敌人。密库、隐藏区域、负重限制下的遗留物品和需要选择的事件仍可能存在。到达楼梯、普通停步和行动耗尽都不会记为清完。

如果要先扫普通区域，执行 `Mission.cmd clear --defer-vaults`，或给底层清图请求附加 `deferVaults=true`。这会暂时跳过需要二次确认或禁止直接进入的门。已见位置保留在 `paths` 和面板的楼层记录中。之后可以按坐标回访。普通门沿用原版探索规则。

### 弓箭手首领战术

网页的「战术编排」可调整顺序、插入技能或连招、开关规则、校验并保存。使用网页自定义配置时，执行 `Mission.cmd clear --allocate` 或 `Mission.cmd fight`，省略 `--policy`。显式指定策略文件会优先使用该文件里的战斗规则。旧批次继续使用启动时的规则，保存后请发送新命令。

修改职业配置中的 `battle.bossPlan.rules` 后下达新批次，已运行的批次不会中途切换。每次从上到下尝试第一条条件满足且当前可用的技能。瞬发技能用完立即重新判断。未学、冷却、资源或射程不足时继续检查下一条。主动技能按原版规则结算，`--steps 3` 仅用于主动要求短批复核时的单独战斗。

- 默认先尝试解除失控。生命低于 80% 尝试治疗，低于 68% 且无盾时尝试补盾，低于 76% 尝试持续回血。距离不超过 2 格时考虑闪避，强敌生命仍高时考虑开启精准射击。各项均受已学技能、可用铭文和资源限制。
- 进攻时优先追射被定身的目标。目标已标记时，视生命、体力和箭数用 Called Shots 或爆头。首领和护卫集中时考虑齐射，然后尝试定身、破片和普通射击。缺箭时装填，超过射程时沿已见区域接近。
- 清图默认危险线为 47%，按角色当前生命到死亡线的比例判断。低于危险线、无法解除失控、弓不可用、视野外重击、没有可用战术或连续 18 次行动没有压低目标生命与护盾总量也没有接近目标时会停下。网页“AI 与性能”显示最近一次规则和目标，事件时间线中的“首领战术”可复盘每次选择。
- `when` 内的条件同时成立才会尝试该条。可按 `name` 精确匹配首领名。可用 `hpBelow`、`foeAbove`、`foeBelow` 设置比例阈值，用 `stamina`、`ammo`、`minRange`、`maxRange`、`foes`、`cluster` 设置资源、距离和数量。状态判断支持 `marked`、`noShield`、`effect`、`without`、`targetEffect`。对自身施放时设置 `self=true`。可用技能和字段校验见 [battle.py](battle.py)，执行逻辑见 [Encounter.lua](lua/Encounter.lua)。

## 运行隔离与构建

- 通过 [Build-AI.cmd](Build-AI.cmd) 重新编译，先保存退出正在运行的 AI 游戏。只换 Lua 时每次启动会自动覆盖相应文件。构建以原版包和原版 Lua 镜像为只读输入，复制至 `.win/ai/source/` 后执行精确匹配补丁。上游不匹配时会报错。二进制在 `.win/ai/source/bin/Debug/t-engine.exe`，目录名来自上游，实际使用 GCC x64、`-O2 -march=native -ffp-contract=off` 与随源码提供的 LuaJIT。在其他架构 CPU 上应重新构建。
- 使用启动器或 AI.cmd 指定独立 home、运行时 DLL、离线参数和命名管道。独立版本关闭 Steam、联网、音频、着色器和常规粒子。不要直接启动内部 exe。启动程序支持用 `--profile` 隔离一套档案，默认 `play`。不同测试进程使用不同的 profile 和端口。禁止同时打开同一套可写档案。
- `.win/ai/play-all/home/T-Engine/4.0/tome/save/` 保存玩家，`.win/ai/play-all/battle.sqlite3` 保存事件，`.win/ai/presets/` 保存建角预设。备份前正常退出，或用 SQLite 的在线备份功能。不要在写入时单独复制主数据库文件。测试副本和时间戳报告在 `.win/ai/` 与 `.win/ai/tests/`。清理构建时保留档案目录。

## 监控和数据

状态页默认 250 毫秒轮询。批次中游戏发布约 4 次状态每秒，地图和汇总分别约每半秒和一秒更新，指令、切图和暂停会触发额外更新。待机时减少发布。CPU 以一个逻辑核心 100% 计。批量行动数、推进的逻辑步、游戏内部时钟、批次耗时和等待下一条控制指令的时间分开统计。等待决策时间包含用户离开电脑的时间，无法代表模型自身推理延迟。

SQLite 使用 WAL 和单写线程。原生编码缓冲满后批量传输，有界队列积压时施加背压。异常、断线或事件序号断裂中断连续执行。不能保证断电或进程被强杀时未提交的尾部数据存活。网页的档案分析与事件导出包含未发现单位，禁止用于指挥。公开控制端只取游戏内观察。网页的 CSV、JSONL 下拉框按所选战局导出，职业、区域、等级筛选作用于查看。

| 表或视图 | 说明 |
|---|---|
| runs / sessions | 一局跨读档保持同一 run，启动产生新 session。原版 High Peak 最终胜利写入 winner |
| events | id 为事件号，session 与 seq 连续标识传输顺序。tick 是游戏内部时钟，action 为本次进程玩家正能量行动计数。NPC 的技能、攻击、状态等有独立事件 |
| units | run 与 unit 唯一，记录最近档案。初次进入、变更和重新加载的快照可从事件追溯 |
| damage | 原始投射值 raw、来源、归属、类型、净减免、标准伤害盾吸收、生效伤害、有效损失和过量。护盾之外的特殊吸收计入净减免。增伤时净减免可能为负 |
| survey / known_places | 楼层状态、回访备注、已知格数及已见地点。分母包括墙壁，无法推断还有多少隐藏地点 |

事件 data 保留更多字段，如来源技能、反射标记、投射物或持续效果。原版没有提供来源的伤害保留空值。攻击命中、暴击计数目前覆盖射击与近战。每标准回合按同一会话和区域的相邻行动时钟差除以 10 近似，排除大地图、大幅跳时和跨会话间隔。早期验收数据在开发期间产生，部分字段后来才开始采集。浏览器可选择死亡事件查看此前时间线。

本轮 9800X3D 实测数据见 [PERFORMANCE.md](PERFORMANCE.md)。性能复现与验收条件见 [BENCHMARK.md](BENCHMARK.md)。
