# 从失败输入生成补充测试

先按已知反例的通过数排序。同分时，对每个已知反例，分别翻转最后一扫描的一个输入或起点的一个保持位。去重后只在已经落盘的历史版本上查询这些测试，以通过数决定从哪个文件继续改。再同分选较早版本。每一轮的 diagnostics 保存了测试内容和逐版结果。候选未写入前，模型和控制器无法查询其验收结果。

| 每个工程限 8 次 | 自锁 | 多开关 | 输送带 | 通过 | 模型前向次数 |
|---|---:|---:|---:|---:|---:|
| [逐项评分](development-model/summary.json) | 6 | 7 | [2](transfer-model/summary.json) | 3/3 | 42 |
| [固定首项](development-first/summary.json) | 4 | 耗尽 | [2](transfer-first/summary.json) | 2/3 | 0 |

[输送带第 2 次](transfer-model/conveyor/02.json)两个版本各通过一个已知反例，补充测试分别通过 3 个和 5 个。控制器保留第 1 次修改，模型再把触点从 FAULT_LATCHED 改绑到 FAULT_DETECTED，两个起点均通过。多开关[第 7 次](development-model/switches/07.json)回到第 2 版继续改。自锁[第 6 次](development-model/latch/06.json)去掉对自身反馈触点的错误反相。

本轮是对已经看过的失败进行回归。模型共写入 15 个候选，12 个未通过。各工程最后一轮的 .patch 相对原件，可独立应用。失败轮次同样保留。未使用外部 API、硬件或现场运行时。
