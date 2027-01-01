# Exp91 · 编译后功能块和历史重放

[预案](../../docs/exp91-protocol.md) · [ST](../../plcbench/native/probe.st) · [原生驱动](../../plcbench/native/driver.c) · [版本摘要](capture/toolchain.json)

用本机已有的 [MATIEC 固定版本](https://github.com/beremiz/matiec/tree/dd35fae5004b5c678a8e31d0afe96fd504f7166b) 将 ST 包装器编译为 C 并加载标准库功能块。驱动模拟切换时的字段传递，依次执行前缀、复制实例和分支输入。构图从真实实例开始，先后观测输入和迁移的结果。共 52 个配置，2,615 个观测状态，1,607 个状态检查了再次到达时的转移。所有 6,483 条 v1 功能块题均为回归。直接执行 927,365 次扫描，包括两条路径的后缀。

首轮 `60486ac` 的适配器误把 `reset_counter` 理解成只清 CV。逐拍前缀相符，但 516 条的切换后状态不符，6 条漏掉风险，均为无外层沿检测的 CTU、历史 `[3]`、正预置值。v1 归档 `model.py` 定义该操作还应清 m 并保留 h。仅修正驱动这一处后，原生图与原生轨迹、Python 模拟、v1 的风险标签和最早分歧拍一致。3,222 条有风险，3,261 条保持。首次错误不能归因于 MATIEC。

[原始失败](../91-initial/result/failures.jsonl.gz) · [首轮结果](../91-initial/result/summary.json) · [修正后](result/summary.json) · [全量图](capture/graphs.jsonl.gz) · [逐拍 Q](capture/traces.jsonl.gz) · [测试日志](checks.txt)

保持结论来自固定周期、有限状态投影上的双状态闭包。定时器记录库内阶段、上拍输入与 ET，Python 采用剩余拍数，仅对照两路输出及最早分歧拍。未覆盖厂商运行时、真实 I/O、调度抢占及现场在线变更。首轮原始代码和目录可在 `60486ac` 复现，当前在 `91-initial` 保留首轮证据。
