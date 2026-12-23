# Radial burst, vapour and inferno family
已优化40个 main-module generator（包括球状/盘状/环形爆/雾/燃烧及 sunburst、quake、arcane storm 等明确同构路径）。
保留所有每粒随机采样及顺序、颜色/alpha演化、原贴图和blend/发射数量；将固定几何、整数角 trig 与128组 exact radius/divisor 曲线共享；原 shader 与具独特时序的路径保持。
生产 C decoder 对450动态用例（三种尺寸×三个 seed/参数，10个另测高级分支）比较29字段 bitwise、updater 发射计数、metadata 和完整 SFMT snapshot。全部40通过，无错误。原始耗时三轮30k中位合计2.12654s→0.92863s，−56.33%。
用已构建的 Linux checkout 运行 `python overhaul/benchmarks/particles/bench_radial.py /path/to/v12-checkout --sdk /path/to/sdk/usr`。单独 benchmark 可选择脚本，不计画面开销。
