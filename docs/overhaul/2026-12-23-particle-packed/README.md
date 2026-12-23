# 云端引擎实测：粒子生成器无表分配路径

原始基线 `1db31a2b`，新改动叠加云端现代化第一阶段补丁（Linux/CMake、LuaJIT 2.1、VM 字节码保护）。

## 改动
原本每颗自定义粒子需要一次 Lua 调用、创建返回表以及 29 次命名字段读取。新增可选的 `generator_packed_v1` 回调，按 `src/particle_generator.h` 的明确字段顺序返回 29 个数值；C 代码直接读位置，保留原 `generator` 表接口供其他脚本和未升级的引擎使用。生产环境首次在光系 `bolt_light.lua` 启用，使用相同粒子定义、每步 30 颗、6 步寿命、180 个槽位和原始密度。两种接口共用采样函数；保留原有未使用的 `rng.percent(40)` 调用及全部颜色、位置、速度计算。错误和 nil 返回统一恢复 Lua 栈，避免错误结果污染后续调用。新增 `ps:stats()` 按需读取线程同步后的初始化状态、是否 packed、活跃颗粒数和槽位数；不参与每帧计算。

## 微基准
Debian 13 / GCC 14.2 / Release，分别使用 LuaJIT 2.0.2 与 2.1.1795877850（官方提交 b82d612），每档 200,000 粒子、5 次交错顺序测量。原始 Lua 脚本作为测试基准，本次调用和解码走生产 C 共享函数；使用引擎 SFMT 源码和同样的 C API 随机数转换。每次重置 seed=50127，比较所有 `particle_type` 字节及最后一个随机数之后的 SFMT 输出；全部通过。额外检查 fallback、nil、错误与 Lua 栈完整性。

| VM | 图块 | 原始时间中位数 | Packed 时间中位数 | 提速 | 耗时减少 |
|---|---|---:|---:|---:|---:|
| 2.0.2 | 32×32 | 303.2 ms | 143.4 ms | 2.11× | 52.7% |
| 2.0.2 | 48×48 | 310.9 ms | 141.3 ms | 2.20× | 54.6% |
| 2.0.2 | 64×48 | 304.6 ms | 146.5 ms | 2.08× | 51.9% |
| 2.1 | 32×32 | 296.8 ms | 98.5 ms | 3.01× | 66.8% |
| 2.1 | 48×48 | 309.8 ms | 104.1 ms | 2.98× | 66.4% |
| 2.1 | 64×48 | 354.8 ms | 135.9 ms | 2.61× | 61.7% |

原始逐轮数据在 [2.0.2 CSV](data/luajit-20.csv) / [2.1 CSV](data/luajit-21.csv)。各运行时内部比较，云端算力波动，不做两个 VM 之间的速度结论。微基准指标只覆盖回调、生成、解码及结果写入，整场混战 CPU、回合时间和 FPS 尚待专门复测。旧报告中该光系脚本占 400 首领场粒子生成量 71.5%，所以是优先转换对象。

## 游戏实机与存档保护
两套运行时均通过独立新档、战斗回归、真实粒子线程加载 packed ABI（记录活跃 150、槽位 180）、正常保存、CRC 与同 VM 重载：
- [LuaJIT 2.0.2](data/smoke-luajit-20.json)
- [LuaJIT 2.1](data/smoke-luajit-21.json)
- [实机关键日志](data/game-markers.txt)
- [跨版本存档拒绝](data/cross-vm.txt)：2.0→2.1、2.1→2.0、无标记旧档→2.1，均在约一秒内拒绝，6 个存档文件 SHA-256 不变。保留旧运行时为默认，候选仅独立档案。

## 复现
```bash
# 在仓库根目录，已具备 Linux 构建依赖
./tools/linux/build.sh
cmake --build .linux/build --target te4-particle-bench
.linux/build/te4-particle-bench \
  overhaul/benchmarks/particles/bolt_light_legacy.lua \
  overhaul/game/modules/tome/data/gfx/particles/bolt_light.lua
python3 tools/linux/smoke.py --packed-particle
# 2.1 候选构建命令见 ../t-engine-modernization.md。
```
用两个 smoke 命令输出的目录运行 `python3 tools/linux/verify_vm_guard.py LEGACY_FIXTURE JIT21_FIXTURE`。

## 后续注意
现有 SFMT 的静态全局数组与索引会被多个粒子 worker 和游戏线程共享，源代码没有围绕每次随机数抽取的锁。单线程原始与 packed 结果位级相同、随机调用顺序相同；全局随机数的跨线程交错仍受调度影响，因此不能从该测试推断相同种子的整场混战可确定性重放。优先单独设计视觉 RNG 和战斗 RNG 分离、记录/回放及存档规则，再做大规模多线程 A/B。暂不改变随机数架构、粒子密度和战斗规则。
