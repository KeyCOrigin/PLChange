# OpenPLC 工程编辑结果

三个工程的原件分别来自 [Basil Saad Alqahtani 的梯形图练习](https://github.com/Basil-Saad/openplc-ladder-logic-exercises/tree/e8527a2bdbf6eb8b9adfcf8ea5c76cf3000bdef5)和 [Yan Sichov 的输送带仿真](https://github.com/YanSich/OpenPLC-Conveyor-Automation/tree/00ea27c68a46ccd9f4e7c15505f276a6f9b8b330)。[变更单](../../fixtures/openplc/jobs.json)由本次实验设计，原作者的工程保持原样。

每份压缩包包含上游 MIT 许可、修改后的完整 project/ 目录和 validation.json。只用于离线复查，未在设备上部署。下表是查看失败后重新运行的结果。

| 工程包 | 实际修改 | 最终补丁 | 模型编辑次数 | 未通过次数 | 验收转移数 |
|---|---|---|---:|---:|---:|
| [自锁](latch.zip) | 启动和停止按钮改成低电平有效，停止优先 | [两处触点](../16-probe/development-model/latch/06.patch) | 6 | 5 | 8 |
| [多开关](switches.zip) | SW1、SW3 低电平有效，SW2 和总停止逻辑不变 | [两处触点](../16-probe/development-model/switches/07.patch) | 7 | 6 | 32 |
| [输送带仿真](conveyor.zip) | 指示灯显示实时故障，低电平有效，电机和锁存行为不变 | [一处触点的绑定和极性](../16-probe/transfer-model/conveyor/02.patch) | 2 | 1 | 1,376 |

**跨仓首测在 8 次预算内失败。** [加长搜索](../14-transfer/README.md)中 Qwen 用了 12 次，固定首项用了 11 次。改进回退规则后，输送带已经是回归样本。最后一轮 Qwen 逐项打分通过 3/3，固定首项通过 2/3。没有证据证明模型能普遍优于搜索。

[逐次记录](attempts.csv)覆盖全部 17 组实验的 155 次落盘，其中 138 次未通过，含对照、加长运行和重复候选。record 是相对 evidence/ 的文件路径，parent 是该轮实际恢复的版本号。每份 JSON 都有同名累计补丁。每组的 00.json 单独保存原件对新需求的初始反例。

- [汇总、文件摘要和验收结果](report.json)
- [从失败反例生成补充测试](../16-probe/README.md)
- [独立编译的 107,032 次扫描](../17-native/README.md)
- [复现步骤和适用范围](../../docs/openplc-edit.zh-CN.md)

## 独立复查

本地无共享对象克隆 e0189ff 后用 Python 3.12.14 运行全仓验证。[37 项测试](verification.log)和[全量离线报告](verification.json)通过，报告和工作目录运行结果逐字节相同。另用 git apply 从原件逐一重建 155 个候选，摘要全部相符。再次从本地权重推理的两个分组与第 16 轮一致，独立编译也再次生成相同文件。见[重复实验摘要](repeat.json)。

开发时还发现补充测试的生成顺序依赖 JSON 字段顺序。已在生成前按变量名排序，增加了先保存再重读的测试。重新推理后，各组通过数、编辑次数和最终文件摘要均未改变。
