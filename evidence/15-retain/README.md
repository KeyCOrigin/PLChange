# 同分时保留更早修好的反例

这次已看过输送带失败记录，三个工程都按回归计。旧版在总通过例数相同时选择最旧文件。本次先比较逐例通过情况，优先保留较早修好的例子，完全相同时再选最旧文件。其余预算、提示及验收不变。

| 方法 | 自锁 | 多开关 | 输送带 |
|---|---|---|---|
| [Qwen 逐项打分](development-model/summary.json) | 6 次 | 8 次耗尽 | [2 次](transfer-model/summary.json) |
| [固定首项](development-first/summary.json) | 4 次 | 8 次耗尽 | [2 次](transfer-first/summary.json) |

[输送带第 2 步](transfer-model/conveyor/02.json)保留第 1 步对触点极性的修正，再修改信号来源。两种方法都得到和加长搜索相同的文件。多开关出现回归，[第 8 步](development-model/switches/08.json)满足了全部四个旧例子，但新反例仍能触发错误。仅按旧例子出现的先后排序会偏向局部改动。
