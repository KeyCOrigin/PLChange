# PLChange 离线工程工作台

直接运行 Python 标准库版本，推荐 Python 3.12 或更新版本。命令从仓库根目录执行。默认使用本地规则，无需联网、模型权重或密钥。只在离线副本中工作，不连接设备。

[Exp61–82 事前工单工作台](../evidence/81-review/README.md)可以从[双栏回放](../evidence/73-review/replay.html)查看 33 张工单的 379 条尝试轨迹。检出仓库后在浏览器里打开 HTML。默认显示 IAG50cm #69，用右侧菜单切换局部排序、遮蔽新增变量或模型首写。Exp80 只包含预先登记的四个本地对照。

```sh
python3 -B -m scripts.verify_tickets --recent
demo=fixtures/ticket-demo
work=$(mktemp -d)
python3 -B -m scripts.ticket_demo --project "$demo/before" --issue "$demo/issue.txt" --out "$work/proposal"
python3 -B -m scripts.ticket_demo --project "$demo/before" --issue "$demo/issue.txt" --reference "$demo/reference" --method redacted --out "$work/checked"
```

无参考只生成 `unverified` 副本。提供参考时默认 `methods`，可用 `preflight` 复现旧排序或用 `redacted` 隐去历史修复引入的变量。`review_required` 表示需要检查工单与目标的对应关系，即使 `local_match` 为真也应复查。输出目录必须全新且在源目录之外。去掉验证命令中的 `--recent` 可一并复核更早的实验。

[Exp50–60 TwinCAT 工作台](../evidence/60-review/README.md)支持真实历史变更回放和自带旧版、参考文件的局部编辑。[离线页面](../evidence/60-review/replay.html)可切换返工策略和反例顺序。运行 `python3 -B -m scripts.verify_history --recent` 复核本轮，去掉 `--recent` 可一并复查此前实验。

[Exp38–49 离线交互回放](../evidence/49-review/replay.html)可在本地浏览器切换不同预算与失败案例。下载[案例包](../evidence/49-review/cases.zip)后可按页面中的路径找到原 XML、每次写入、反例和接管轨迹。运行 `python3 -B -m scripts.verify_research --recent` 复核新增阶段。见[读单、搜索和训练对照报告](../evidence/49-review/README.md)。

## 五步复现

```sh
base=$(mktemp -d)
python3 -B -m scripts.plchange import fixtures/holdout/Gearpro17/1.xml "$base/work"
python3 -B -m scripts.plchange generate "$base/work" --tasks 20
python3 -B -m scripts.plchange run "$base/work"
python3 -B -m scripts.plchange evaluate "$base/work"
python3 -B -m scripts.plchange export "$base/work" "$base/out"
```

示例原件来自 [CODESYS 工程](../fixtures/holdout/sources.json)。20 是上限，实际生成 4 个不同的局部任务。默认策略用 2 组输入补测和 4 次写盘完成 4 题。换工程时替换第一步的 XML 文件或提供包含 plc.xml 的目录。工作目录和导出目录均应尚未创建。保留来源与许可，导出文件只供离线复核。

- 导入时校验原件和可编辑副本。读取标准 POU 下的 LD。若没有这种梯形图，再读取实例扩展数据中动作体的 LD。扩展格式只投影出动作体供模拟，导出时逐触点映射回原件，重新投影核对。混合格式当前只使用标准 POU。
- 生成时从线圈或功能块输入端回溯到左母线。对独立的布尔入口信号改变极性，生成目标行为，原件不可直接通过。跳过空路径、边沿触点、非布尔依赖和规模超限的网络，原因记录在 generation.json。每题最多 6 个信号、8 个触点。目标表由环境持有。
- 默认 limit2 根据可见反例构造可行候选，优先挑选能区分候选的输入，最多补测两次。也可以在 run、evaluate 和 export 三步用同一个 `--agent` 选择 rule、first 或 random。模型策略用 qwen-one 或 deepseek-one，只有显式执行远程 run 且给出正数 `--usd` 才会发起请求，只有匿名化局部图和测试历史进入提示。费用按本机共享账本累计。回放和导出不发请求。
- 每次写盘都从指定父版本构造修改，重新载入 XML，检查全部布尔输入。导出包内 original.xml 是原件，artifacts.json 记录每次修改的源文件摘要。各任务目录保留相应版本、失败样例和 trace.json。对扩展格式，轨迹中是投影文件的摘要，artifacts.json 中是还原后的完整文件摘要。

## 重放一个实际模型返工案例

下面是 Exp36 的 Qwen 首测。先后两次单点修改都失败，随后模型回到版本 0，联合翻转两个触点通过。第 3 至 5 次决策提交重复版本，消耗步数，未写盘。

```sh
base=$(mktemp -d)
python3 -B -m scripts.agent_xml evidence/36-blind/runs \
  --catalog evidence/36-blind --data fixtures/holdout \
  --export qwen-one-feedback 0561a1cd95c530f1 "$base/trace"
```

检查导出的 v0.xml 至 v3.xml 和 trace.json。该例的结构和目标在开发库出现过，仅用于讲解流程。另有[未见结构上的失败](../evidence/36-blind/runs/qwen-one-feedback/0218cf37229af1ac.json)。

## 整工程和局部任务的区别

上述五步处理单个 PLCopen XML 内的局部布尔网络，校验的是引脚前的信号，其他梯级、功能块内部和硬件行为未纳入。完整的 OpenPLC Editor 工程使用[声明式逐拍规格](../evidence/30-import/README.md)和 `python3 -B -m plcbench.portable`。跨版本状态迁移用[另一项独立实验](../evidence/34-switch/README.md)。三者分开计分。

全量离线复核使用 `python3 -B -m scripts.verify_workbench`。该命令包含上游 104 题、先前的跨仓实验、Exp30–37 及模型动作回放。它复算已有回答对应的执行结果，不重新采样远程模型。
