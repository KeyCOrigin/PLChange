# PLChange 跨仓盲测与失败追因

**冻结策略首次通过 6/10。根据失败改进后，同一组题回归通过 10/10。** 固定首项对照在两次实验中也分别通过 6/10 和 10/10。能够稳定复现的是编辑器与反馈策略的改进。没有证据表明必须调用 Qwen 才能得到同等通过率。

[下载首测 4 个失败工程](../27-results/blind-failures.zip) · [下载 10 个通过的工程](../27-results/regression.zip) · [完整汇总](report.json) · [复跑指南](../../docs/research-transfer.zh-CN.md)

三个新仓库提供了 5 个真实开源 OpenPLC 工程，10 张变更单由本次离线实验设计。每题都有自己的完整工程副本。包内附原许可、累计补丁和验收结果。通过包由第 24 轮导出，已与最终第 28 轮按文件摘要核对。原题目、验收函数和输入解释在模型首次执行前固定。作者可见源文件，不保证公开代码未进入模型预训练数据。未启动设备通信、实体 PLC 或厂商运行时。

## 每题结果

每格为首次通过需要的写盘次数。失败表示用完 8 次仍未达到要求。括号里的数字是最终版本的累计字段操作数。组合修改允许在一次写盘中变更多处触点。

| 仓库 | 任务 | 首测 Qwen | 首测固定首项 | 最终回归 Qwen | 最终累计差异 |
|---|---|---:|---:|---:|---|
| Vic-Wele | station-green | 失败 | 失败 | 1（2） | [绿灯改绑](../28-interaction/paired/joint/station-green/01.patch) |
| Vic-Wele | station-red | 3 | 3 | 3（3） | [红灯](../28-interaction/paired/joint/station-red/03.patch) |
| gigimcc4 | garage-ajar | 3 | 3 | 2（2） | [门位显示](../28-interaction/paired/joint/garage-ajar/02.patch) |
| gigimcc4 | garage-remote | 失败 | 失败 | 1（2） | [远控信号显示](../28-interaction/paired/joint/garage-remote/01.patch) |
| HaithemJebali | logic-panel | 5 | 6 | 4（4） | [组合逻辑](../28-interaction/paired/joint/logic-panel/04.patch) |
| HaithemJebali | logic-route | 失败 | 失败 | 2（3） | [分支改绑](../28-interaction/paired/joint/logic-route/02.patch) |
| HaithemJebali | vote-equal | 2 | 3 | 1（2） | [相等判断](../28-interaction/paired/joint/vote-equal/01.patch) |
| HaithemJebali | vote-majority | 失败 | 失败 | 1（4） | [多数表决](../28-interaction/paired/joint/vote-majority/01.patch) |
| HaithemJebali | memory-off | 4 | 5 | 4（4） | [清除优先](../28-interaction/paired/joint/memory-off/04.patch) |
| HaithemJebali | memory-on | 6 | 3 | 2（2） | [置位优先](../28-interaction/paired/joint/memory-on/02.patch) |

## 哪些现象值得继续研究

| 观察 | 判别实验 | 目前能支持的结论 |
|---|---|---|
| 文件字段和执行环境有隐含约定 | [工程依赖](../22-diagnostics/observations.json) | 车库两处 ready 缺类型。检测站若把两个只读 Q 寄存器当作常零，8 个输入中有 3 个改变输出。应在导入时显式校准 |
| 预算、顺序及分数敏感 | [同前缀加长及扰动](../22-diagnostics/README.md) | 预算翻倍使原策略从 6 到 9 题。相同触点提示丢失位置，补上编号能打破平局，却只改变 9 个决策点中的 3 个首选 |
| 训练与表示失衡 | [小排序器实验](../25-training/README.md) | 使用旧三工程 42 个候选训练。高学习率下，裁剪使隐藏激活饱和占比从 98.2% 降至 21.8%。仅为独立小模型的现象，未微调 Qwen |
| 消融方向反转 | [组合动作](../23-refit/README.md)和[换父版本](../24-balanced/README.md) | 联合动作总体由 7 到 9 题，多数表决却从通过变为失败。控制好回退分支后，此题恢复 |
| 失败按结构聚集 | [初始失败](../21-blind/README.md) | 3 道改绑题全失败，另 1 道涉及重复变量。只有 3 个仓库，工程和题型相互关联，不能外推总体失败概率 |
| 多次模型推理的收益有限 | [两种干预](../28-interaction/README.md) | 首测 174 次前向、39,012 个输入 token。最终为 15 次、3,155 个 token，另有 547 条局部预演轨迹。最终固定首项也能通过全部 10 题 |
| 通过旧例子仍会出错 | [每次编辑索引](../27-results/events.csv) | 模型首测 55 次落盘中，11 次通过所有已知反例后又出现新反例。完整验收仍有必要 |
| 不同文件可以实现等价逻辑 | [全空间诊断](../22-diagnostics/README.md) | 按题计 230 个候选对应 172 种单拍行为，13 种文件满足目标。只比较补丁文本会漏掉替代解 |

**最有价值的压力测试是多数表决。** 看过失败并调整回退后，模型和固定首项都能完成全部题目。再随机打破候选平局，多数表决仅 7/32 通过。扩大输入范围后为 18/32。单独开放有条件的双组修改后为 32/32。最后一个方案只需在四个已知或邻近输入上试算，就有唯一最佳候选。这一题无需模型打分。32 次重排仍是同一道题，双组规则对新工程的效果有待另一次冻结首测。

## 证据入口

- [策略锁定](../19-freeze/README.md) → [来源与原行为](../20-intake/README.md) → [首测封存](../21-blind/seal.json)。前后提交为 a8f984a、80b488e、6f30d4a。
- [前 642 次落盘](../27-results/events.csv)和[后 86 次落盘](additional.csv)，共 728 次，577 次失败。含首项对照、加长重跑和各消融，不含额外随机池或小网络训练。按记录路径可打开每个失败输入、模型分数、候选、父版本及同名补丁。
- [独立编译](../26-native/README.md)覆盖 225 个不同文件。108,208 次扫描与解释器逐字节一致。编译一致只说明执行语义吻合，满足变更单仍需逐拍与参考行为比较。

## 最终复核

本地独立克隆 a6a579c 后用 Python 3.12.14 复算，工作区保持干净。Python 3.14.8 在原目录的输出除 Python 版本字段外与克隆一致。[测试日志](verification.log)包含 43 个通过的单元测试。[全量报告](verification.json)保留原有 104 题和各阶段核验。[复现实验摘要](repeat.json)还包含 728 份独立应用的补丁、两次模型重复运行及原生重编译结果。

开发期间有一项防篡改测试最初把设备映射重新写成与原件完全相同的空对象，预期拒绝却未触发。修正为实际追加一个空格后，校验器按字节拒绝了修改。该问题是测试构造错误，未改动盲测结果。
