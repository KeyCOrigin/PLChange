# Exp104 · 解除两个端口必须同步的限制

[设计](../../docs/exp104-105-protocol.md) · [原生重放](capture/runs.jsonl.gz) · [完整轨迹](result/runs.jsonl.gz) · [时刻改变归因的样本](result/swaps.jsonl.gz) · [原方案复用](result/retarget.jsonl.gz) · [复核](checks.txt)

这是挑出 Exp103 的失败后做的回归。来自 [RoboTel](https://github.com/weingrill/RoboTel/blob/8acf3760c48b165a99844a8cafd1006fc851ccf5/TwinCAT%20RoboTel/TwinCAT%20RoboTel/RoboTelRuntime/POUs/Environment.TcPOU) 的双块接线中，`TON(x OR NOT y, 60 s)` 的输出接 `TOF(120 s)`。先前给 x、y 同一个脉冲，首块就始终收到真值。这里假设两个端口可以独立设置。未证明工程能到达这些状态。输入与周期按组合计数，有重复轨迹。

| 输入限制 | 上游重置后下游分歧 | 测试组合 |
| --- | ---: | ---: |
| 同步，含常量 | 0 | 1,280 |
| 异值常量 | 0 | 640 |
| 反相翻转 | 95 | 640 |
| 只改变一位 | 190 | 2,560 |

首个反例 `20001` 的周期是 30 s，x 恒为 0，y 由 0 在第 9 号扫描变为 1（起点为 0）。切换后第 5 拍出现下游分歧。对每个非首拍做 ±1 ms 移动，30 次中 2 次不再观察到分歧。5,150 组均通过双实现核对。

反相驱动第二端口，保留原三条计划的时间、第一端口和拍次预测。规则、完整接线的 Qwen 和 SmolLM 均能构造出一条分歧，只有规则同时猜中拍次。这个改动由实验者给出，不能记作模型自主发现。

另在 Exp102 的 979 条基本时序里找到 10 条，来自 7 个结构。只改一个扫描点 1 ms，就会在两种重置中交换唯一影响下游输出的块。每条只保留第一个满足条件的变体。
