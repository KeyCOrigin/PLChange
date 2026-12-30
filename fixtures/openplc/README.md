# 离线工程原件

| 工程 | 原始目录 | 上游许可 |
|---|---|---|
| 自锁面板 | [Basil Saad Alqahtani · 练习 03](https://github.com/Basil-Saad/openplc-ladder-logic-exercises/tree/e8527a2bdbf6eb8b9adfcf8ea5c76cf3000bdef5/openplc/exercise-03-latching-circuit) | [MIT](latch/LICENSE) |
| 多开关面板 | [Basil Saad Alqahtani · 练习 07](https://github.com/Basil-Saad/openplc-ladder-logic-exercises/tree/e8527a2bdbf6eb8b9adfcf8ea5c76cf3000bdef5/openplc/exercise-07-master-control-switch) | [MIT](switches/LICENSE) |
| 输送带仿真 | [Yan Sichov · src](https://github.com/YanSich/OpenPLC-Conveyor-Automation/tree/00ea27c68a46ccd9f4e7c15505f276a6f9b8b330/src) | [MIT](conveyor/LICENSE) |

每份 project/ 都是指定提交中的完整子目录。[来源清单](sources.json)记录原路径、Git blob 和 SHA-256。两个仓库分别克隆到同一目录、保留原仓库名后，可执行 `python3 -m scripts.freeze_openplc 克隆目录 新目录` 重新提取 Git 原件。该命令只读本地对象库，不执行工程中的代码。

[变更单](jobs.json)是本次另行设计的离线仿真需求。原件没有植入故障，原作者没有提出这些变更。前两项用于开发，输送带留到同一策略冻结后再运行模型。开发者事先检查了三个工程的结构，输送带仅允许编辑指示灯所在梯级的触点。请勿用于设备控制。

[去重记录](../../evidence/11-projects/isolation.json)对照 full/refs.csv 中的仓库和程序 blob，以及归档 104 项任务的原始 XML 字节摘要。它不能排除其他格式下逻辑相似、相同的教学题型或语言模型预训练接触。
