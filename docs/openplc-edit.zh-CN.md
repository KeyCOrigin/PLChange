# 在 OpenPLC 工程副本中返工

[下载三个工程包](../evidence/18-delivery/README.md) · [原件和许可](../fixtures/openplc/README.md) · [所有编辑及失败输入](../evidence/18-delivery/attempts.csv)

## 如何复核

在仓库根目录使用 Python 3.12。以下操作只用标准库，无需网络、模型或编译器。

```sh
python3 -B -S -m scripts.verify_local
python3 -B -S -m scripts.export_openplc
```

第一条检查全仓。第二条只复核本轮工程实验，重建模型菜单和评分，重新编辑临时工程，从磁盘重读，重跑反例及可达状态，逐字节对照已保存的本机编译输出，再解包核对全部交付文件。它使用已存模型分数，不重新推理。新建目录时运行 `python3 -B -S -m scripts.export_openplc --create 新目录`。

### 看懂一次失败

以输送带为例，第 1 次把故障锁存触点翻成常闭。若保持位初值为 1 且当前故障输入为 0，指示灯仍为 0，需求要求为 1。[记录](../evidence/14-transfer/ranked/conveyor/01.json)含起点、每拍输入和首次分歧。可以恢复这个失败工程，与最终通过的工程对比。使用尚不存在的输出路径。

```sh
python3 -B -S -m plcbench.ldagent restore evidence/14-transfer/ranked conveyor .plchange-evidence/failure-demo --round 1
python3 -B -S -m plcbench.ldagent restore evidence/16-probe/transfer-model conveyor .plchange-evidence/pass-demo
```

不给 --round 时仅允许导出已通过的结果。两个目录都含 project/pous/programs/main.ld 和独立的 validation.json。核对任一轮时，按 base 找到父版本。JSON 中的 action 是单步操作，同名 .patch 是相对原件的累计差异。以 1 开始编号梯级，以 0 开始编号节点，r7n1 指第 7 梯级的第 2 个节点。中断前已完成的轮次也会留在目录里。

## 重新推理

使用 [固定的本地依赖](../scripts/agent-requirements.txt)和 Qwen/Qwen2.5-0.5B-Instruct 的 7ae557604adf67be50417f59c2c2f167def9a775 快照。设置 MODEL_DIR 指向本机快照目录。模型权重、配置和词表在推理前核验。脚本离线运行，输出目录必须新建。

```sh
PYTHON=.venv-plchange/bin/python bash scripts/run_openplc.sh .plchange-evidence/openplc-new
```

脚本对两个分组各运行一次，按最终策略从原件开始，自动回放并导出已通过的工程。单独回放一组可用 `python3 -B -S -m plcbench.ldagent verify evidence/16-probe/transfer-model`。单独运行固定首项对照可用下列命令。追加 --model "$MODEL_DIR" 后由模型打分。

```sh
python3 -B -S -m plcbench.ldagent run .plchange-evidence/openplc-first --mode probe --split transfer --budget 8
```

## 版本决策及验收

| 阶段 | 对照和调整 | 记录 |
|---|---|---|
| 11 | 分别对原行为和变更需求校准，确保未改原件能触发反例 | [基线](../evidence/11-projects/before.json) |
| 12 | 从当前版本继续改。多开关反复破坏旧例子 | [串行](../evidence/12-serial/README.md) |
| 13 | 重测历史版本，允许回退。比较选字母和逐项评分，冻结跨仓策略 | [开发结果](../evidence/13-feedback/README.md) |
| 14 | 对输送带首次推理。前 8 次失败，另报加长结果 | [首次跨仓](../evidence/14-transfer/README.md) |
| 15 | 同分时保留先修好的例子，输送带通过，多开关退步 | [失败复盘](../evidence/15-retain/README.md) |
| 16 | 变化一个输入或保持位，生成补测，在旧版本上执行，选择下一次修改的起点 | [最终回归](../evidence/16-probe/README.md) |
| 17 | 全部版本由 OpenPLC 转译，再编译为本机代码执行 | [交叉验证](../evidence/17-native/README.md) |

模型每次从一组合法操作中选择，只能翻转允许梯级上的触点，输送带还允许把指示灯输入改绑到图中已有的布尔信号。模型不接触验收实现、全图搜索统计或未来测试结果。它看到的是需求、可选操作和已观测反例。逐项评分用 Yes 和 No 两个 token 的分数差给候选排序，强制单选时跳过推理。控制器负责操作边界、版本管理、反例测试、回退与停止。每次写盘算一次编辑，前向次数和补测次数另计。

只支持本批工程的布尔触点、并联路径、普通或置复位线圈、R_TRIG 和单个 20 ms 周期任务。以声明顺序枚举输入，按梯级即时写入。初始内部状态清零，FAULT_LATCHED 分别以两种初值启动。独立参考函数和工程并行执行，逐拍比较所有输出、局部位和边沿记忆，直至可达状态对闭合。没有模拟保持数据落盘时序、任务抖动、现场接线或设备安全。

## 重新编译验证

需在本地准备 [OpenPLC Editor 源码](https://github.com/Autonomy-Logic/openplc-editor/tree/e4781242bc839853f43cc5c170bda6210681c0b9)及 [MATIEC 源码](https://github.com/beremiz/matiec/tree/dd35fae5004b5c678a8e31d0afe96fd504f7166b)。固定提交号见链接。前者只读取 [8 个有摘要的 TypeScript 文件](../scripts/editor-sources.json)，无需安装编辑器。后者用干净 Git 副本构建。设置 EDITOR_SRC 和 MATIEC_SRC 指向相应目录。需要 Node 24、CMake、Bison、Flex 及 Clang。

```sh
cmake -S "$MATIEC_SRC" -B .plchange-evidence/mat-build -DCMAKE_BUILD_TYPE=Release
cmake --build .plchange-evidence/mat-build --target iec2c --parallel 4
python3 -B -S -m scripts.native_openplc --build .plchange-evidence/new-native \
  --editor "$EDITOR_SRC" --matiec "$MATIEC_SRC" --iec2c .plchange-evidence/mat-build/bin/iec2c
```

核对输出的 native_sha256 与[原始结果](../evidence/17-native/summary.json)。编译使用转译后的逻辑正文和测试功能块封装。未启动完整的 OpenPLC 编辑器或运行时。
