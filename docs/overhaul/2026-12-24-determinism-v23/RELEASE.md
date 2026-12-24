# v23 release / 发布说明

GitHub 基础 v14: bf3ed4efa3a0a40eba8e5162b682e06316b35dad。此分支包含 v15～v23 的累积成功候选代码，Original 不变。

- v15: 同轨迹逻辑优化，云端配对逻辑 103.877 → 91.590 秒（约 -11.83%）。
- v16～v19: 完整存档精度与引用身份、AI持久化状态、地图效果对象身份、视觉/逻辑随机流隔离。
- v20～v23: 投射物路径及已命中对象、地图层严格排序，修复实际存读档回调顺序分叉。经过25职业各16 Boss、额外100万HP、100/25%各完整120 tick，以及第60实际保存加载后的剩余60全量逐步验证。
- 从v14干净应用47文件累计源码补丁后，全部28,739个Overhaul文件与验收树逐字节相同；重新编译并用归档固定档又跑满120 tick，独立校验通过。
- 新 golden 在此目录，保留历史 golden。Windows WGL 实机验证仍待执行。

合成固定档及原始证据另存于交付包 ToME4-v23-deterministic-baseline.zip。第0 tick游戏档SHA256 058606d82b8359755a5562c94b6b2861d151b07005a221473d7b765499e8f2f8；第60实际checkpoint游戏档SHA256 42b423458a3afbd9fdaf300d6ca80502f254f9cfa137284eb4eca95547bece44。不要覆盖日常玩家存档。完整build请参考根目录README与Build-Overhaul.cmd。
