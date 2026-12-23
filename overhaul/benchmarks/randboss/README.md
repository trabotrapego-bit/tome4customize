# 50 级随机首领同场混战

在 Windows 开发环境的仓库根目录运行。先用 `Build-Overhaul.cmd` 生成与源码一致的本机构建。每次测试在 `.win/tests/randboss-日期-时间-微秒/` 下重新链接一份计时引擎，为每档人数使用独立的离线主目录。运行完自动关闭该档测试进程。不要同时运行多场，以免互相争抢资源。

```powershell
py.exe -3.13 -B overhaul/benchmarks/randboss/run.py 400 256 128 32 --turns 12 --mode plain
py.exe -3.13 -B overhaul/benchmarks/randboss/run.py 400 --turns 12 --mode focus
py.exe -3.13 -B overhaul/benchmarks/randboss/run.py 400 --turns 12 --mode focus --density 25
```

将第一行输出的测试目录、其中的人数目录或一份 TSV 的路径传给 `summarize.py`。下面的命令可直接检查已归档的 400 人样本。

```powershell
py.exe -3.13 -B overhaul/benchmarks/randboss/summarize.py docs/overhaul/2026-12-23-randboss-battle-profile/focus-400.tsv --rounds --verbose
```

- `plain` 只测逻辑与显示回调的总时间，适合比较规模。`detail` 加入常用 Lua 调用分项。`focus` 进一步拆分飘字、日志、攻防计算、附着与粒子管理，输出最慢的逻辑步和绘制帧。分项按最内层计时，每段时间只归一处。不同模式的分项不可直接相减。
- 场地 30×18 格，玩家隔墙旁观，不行动、不领击杀经验，手札自动收下。六种人形模板使用游戏的单职业随机稀有怪生成逻辑，等级 50、阶位 3.2，正常分配装备、技能、召唤物和 AI。每个首领一个阵营，开战前逐对检查双方敌对。召唤物保留游戏原有归属。每 10 个逻辑步记为一回合。
- 默认种子 50127，用 `--seed` 修改。随机职业、装备和战斗结果仍会波动。同种子只用于控制起始条件，不能保证逐帧重放。测试窗口保持可见，光标留在地图外，避免手动操作。
- `measurements.tsv` 保留开局名册、逐回合累计计时、每次逻辑和显示回调、帧间隔以及工作线程读数。`ROUND` 中的首领数、演员总数、投射物、地图粒子发射器和 Lua 堆大小为回合末快照。演员总数包括玩家及召唤物。帧间隔为 0 表示首帧或跨截图间隔，分位数计算跳过。截图保存在该档的 `home/T-Engine/4.0/tome/screenshots/`。
- 回合计时不含首领生成、截图和输出统计表的主要开销。帧率指实测绘制回调次数除以计时秒数。Windows 线程 CPU 时间可并行累加，与墙钟时间分开看。粒子锁计时包含加锁函数本身，已包含在回调计时中。绘制耗时包含主线程提交指令和可能的等待，不能据此计算 GPU 利用率。
- 独立程序仅临时插入计时、显卡识别和粒子线程计数。编译依赖 `.win/build-x64/build.ninja`、现有对象文件和 MinGW 工具链。遇到 Lua 错误、弹窗、超时或中断的样本保留现场，汇总脚本只接受完整记录。

## 固定战前快照（Linux 云端）
用 `run_fixture.py` 保存一次全部 Boss 生成后的第 0 tick，后续克隆同一存档并恢复 RNG 内部状态，比较初始状态和战斗轨迹。详见 [固定快照验证](../../../docs/overhaul/2026-12-23-randboss-fixture/README.md)。
