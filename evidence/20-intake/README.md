# 首测前锁定样本

在 a8f984a 后选择三仓五个新 OpenPLC 工程。每个工程两张本地模拟变更单，独立起步。31 个文件保留原始内容及 MIT 许可。按工程目录取配置、设备映射、数据类型、POU 和许可，不运行上游脚本。所有 10 项均进入首测。

| 仓库及固定版本 | 工程 | 验证边界 |
|---|---|---|
| [Vic-Wele](https://github.com/Vic-Wele/label-inspection-station/tree/f1ca63df9298efa8e76d2db057e592b6f08ab94d/plc/station_plc) | station | 两盏灯。将只有读操作的 pass_flag 和 fail_flag 当作外部可控布尔位，保留原 Q 地址 |
| [gigimcc4](https://github.com/gigimcc4/PLC-yolo-garagedoor/tree/2c08ab176bb514fda83af6ca029d6fb3585cfdb3) | garage | 仿真全部 7 个梯级。三个只读 MX 位作为输入。仅改指示灯，ready 两处缺省类型根据声明补给解释器，不回写 |
| [HaithemJebali](https://github.com/HaithemJebali/sps-kontaktplan-openplc/tree/f3b8b37d456335efb0edb52a261362213e60812b/projekte) | logic、vote、memory | 组合逻辑、异或与多数表决、两种优先级的教学自锁。声明中的注释保留在原文件 |

筛选时排除了之前看过源文件的仓库、未找到明确再分发许可的工程、没有合适梯形图的仓库。Automatic-Sorting 的目标涉及多线圈和控制回路，openplc-modbus-sensor-lab 只有单梯级且涉及非布尔块，未纳入本次面板任务。只为题目编写者检查了格式和行为，模型未提前收到源文件或参考答案。

[原件清单](../../fixtures/transfer/sources.json) · [去重记录](isolation.json) · [变更单](../../fixtures/transfer/jobs.json) · [原行为和初始失败](baseline.json)

每个项目从全零状态开始检查整个布尔程序，忽略 I/O 通信及设备时序。所有可能的模拟输入均可取，包含实际接线未必允许的组合。与独立原行为规则核对无差异后才启用新规格。各任务完整可达状态遍历是验收步骤，不用于提前选动作。复核旧实验用 scripts.verify_local，首测执行用 scripts.holdout。
