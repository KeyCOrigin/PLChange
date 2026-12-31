# PLChange · Agent 离线工作台

本分支使用 [公共层](../plcbench/core)，可独立于验证分支和旧 dev 执行。以下命令使用 Python 3.11 及以上版本的标准库，无需网络、模型权重和历史缓存。所有编辑均在离线工程副本内完成。

## 反例与修复回放

```bash
python3 -B -m unittest discover -s tests
python3 -B -m plcbench.agent.discover --id 2b1b9a723b0d35a5 --mode feedback --budget 12
python3 -B -m plcbench.agent.replay
```

第二条在固定预算内按观察结果选择历史和输入，默认取第一个可用选项。预算耗尽不能证明安全。第三条根据 [p067 记录](../fixtures/agent/p067.json) 重算模型选项、仿真轨迹和三次修复。差异在切换后第六拍抵达 X，前两轮有新反例，第三轮选择 `M&N`。

`feedback=recorded` 表示读取历史反馈，不能用回放替代新的验证。可以将独立检查函数传给 [repair.fix](../plcbench/agent/repair.py) 或 [replay](../plcbench/agent/replay.py)。仅在两条线合并后，以下代码可重新核对每轮反馈。

```python
from plcbench.agent.replay import EXAMPLE, replay
from plcbench.core.data import read, t2_inputs
from plcbench.verification.migration import Checker

record = read(EXAMPLE)
job = t2_inputs()[record["id"]][1]
print(replay(record, job, check=Checker(job, "boolean").test))
```

## 工程编辑

```bash
work=$(mktemp -d)
python3 -B -m plcbench.agent.ldagent run "$work/ld" --mode history --budget 5
python3 -B -m plcbench.agent.ldagent verify "$work/ld"
python3 -B -m plcbench.agent.ticket_demo --project fixtures/ticket-demo/before \
  --issue fixtures/ticket-demo/issue.txt --reference fixtures/ticket-demo/reference \
  --out "$work/st" --method redacted
```

- [OpenPLC 工程](../fixtures/openplc/README.md)保留三个原件、许可、摘要和离线需求。`verify` 重算反馈、补丁和审核结果。`restore` 可导出指定步骤供复查。
- [TwinCAT 工单](../fixtures/ticket-demo)只检查局部表达式。没有参考版本时结果标为 `unverified`。有参考版本时，命中一个位置也不能推断工单完成。对跨分支、常量替换等情况保留人工复查提示。
- [PLCopen XML](../plcbench/agent/repair_xml.py)的原始目标表由环境保存，探测和写入分别计数。可用 `python3 -B -m unittest discover -s tests -p test_xml_agent.py` 检查回放与预算。

`--model` 可选，指向 [model.py](../plcbench/agent/model.py) 所列的 Qwen2.5-0.5B 本地快照，依赖见 [agent-requirements.txt](../scripts/agent-requirements.txt)。工单的远程策略须显式选择并加 `--live`，可能把工单和代码片段发送到外部。上述示例均未启用。

## 历史材料

取自 [24f24e1](https://github.com/KeyCOrigin/PLChange/tree/24f24e105c6ae3057ddc39762fadc78c3cab2db5)。保留 Exp7–10 的反例和状态映射返工、OpenPLC 与 XML 的离线编辑、TwinCAT 的定位与反馈流程。批量扫仓、历史消融、原始失败与完整报告可在 `archive/aokiuuz-exp0-82` 复核。旧结果沿用开发集、冻结首测和回归归属，不计为新增盲测。
