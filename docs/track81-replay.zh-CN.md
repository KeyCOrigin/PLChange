# PLChange 离线任务复现

在仓库根目录用 Python 3.11 或 3.12。建包、参考运行和回放只用标准库。下面的命令不联网，也不依赖显卡。每次使用新的输出目录。

```sh
D=$(mktemp -d)
python3 -m unittest discover -s tests -v
python3 -m plcbench example 2b1b9a723b0d35a5 "$D/source"
python3 -m plcbench pack "$D/source" "$D/pack"
python3 -m plcbench reset "$D/pack" "$D/work"
python3 -m plcbench run "$D/pack" "$D/reference"
python3 -m plcbench replay "$D/pack" evidence/01-reference/p067
python3 -m plcbench suite "$D/all"
```

示例从随仓库提供的 Exp4 中找到对应的两份 XML。pack 将材料和版本化的 task.json 封装到新目录。reset 只重置本工具管理的工作副本，保留原任务包，遇到额外文件会停止。run 和 replay 会自行从同一包恢复临时副本。每个新运行目录包括配置 run.json、动作 trace.jsonl、交付物 report.json、评分 score.json 和文件摘要 hashes.json。哈希用于查错，不能认证作者身份。

## 换一份材料

用另一编号 438ccbd893ddcc9b 重跑 example 和 pack，或建立只含 old.xml、new.xml、source.json 的输入目录。source.json 至少需填 id、source、rights、group、split 五个非空字符串。source 记录仓库、提交和文件名，rights 记录授权范围。无须提供标准答案。两个 XML 手工指定版本顺序。程序自动解析、验证接口和冷启动等价性，生成任务清单及校验值。

当前只支持 Exp4 风格的 PLCopen XML 子集。每份文件有一个 LD 功能块，变量均为单个大写字母的 BOOL，默认零初始值，至多 5 个输入和 10 个线圈。每个线圈写一次，路径由左电源轨经串联触点到线圈，允许并联。按文档顺序执行。暂不支持定时器、边沿触点、置复位、完整厂商工程和多任务。请先人工确认来源和子集适用性。所有结论仅适用于约定的离线模型。

## 评分与回放

- diff 检查删除或增加的变量。cold 检查冷启动并统计所有非空历史可达的状态对。search 从全部切换点按指定拍数搜索，返回反例候选、已穷尽或尚无结论。simulate 执行给定的前后缀，输出每拍为真的变量和第一次分歧。submit 将选定类别及相关工具证据组装成报告。
- 评分器独立于模型重新运行同一语义引擎，分类正确、证据有效、工具记录与正确报告对应各 1 分。3 分通过，1 至 2 分部分完成，0 分失败。重放核对每条工具反馈、终止条件、产物及评分。坏轨迹直接报错。有效回放也能重现模型错误。
- 在风险题上可换用不同的有效输入序列。保持题要求完整搜索闭包，拒绝题要求列出删除的变量。参考流程逐次加深一拍，默认最多 12 次操作。即使覆盖 104 个方向也只能说明参考流程与评分器相容。tests 中另行对照上游标签和已有反例。
- 布尔代码由有序梯级组成。每行首词为线圈，其后各词为并联路径，词内为串联触点，小写表示取反。输入整数的最低位对应第一个输入。p067 的 [10 步记录](../evidence/01-reference/p067/trace.jsonl) 展示了连续加深、回放和提交过程。

## 一条命令复核

在根目录执行 `python3 -B -m scripts.verify_local > verify.json`。该命令另建临时目录，重做原始基线、104 个参考任务、5 组模型操作回放、换材料和 5 个评分校准案例。输出包括每种错例和替代解法的逐项判定。返回非零时检查报错。此过程不会重跑模型。单独复核某组用 `python3 -m plcbench.records evidence/03-guarded`。

## 换用带周期和工程变量名的材料

```sh
D=$(mktemp -d)
python3 -m scripts.swap_mixer "$D/input"
python3 -m plcbench pack "$D/input" "$D/pack"
python3 -m plcbench reset "$D/pack" "$D/work"
python3 -m plcbench replay "$D/pack" evidence/06-mixer/reference
python3 -m plcbench replay "$D/pack" evidence/06-mixer/agent
```

旧版取自压缩包中 ESBMC-PLC 的 g_batch_mixer 示例。新版是本项目为测试换材料而构造的重构，将搅拌条件写入新增的 Permit，然后赋给 mixer。两版 alarm 都取 lid_open。时间间隔 10 ms，仿真观察扫描结束时的布尔量。脚本重建两份源文件，解包后人工可核对新旧变量、变更目的和使用授权。原作者和许可见 [task.json](../evidence/06-mixer/task.json)。这个变更属于开发集同一来源的演示。

对自有材料，在 source.json 加入 `"adapter": "cyclic-bool-1"`。只支持单个 program、一个固定周期任务、一个实例、具名 BOOL 和上述简单连线。程序自动检查周期是否一致、创建变量名映射并保留原件。设备地址、复杂功能块、多任务、外部依赖等需要另写适配器。该检查不能替代厂商编译器。

## 本地模型实跑

首轮使用 macOS arm64、Python 3.12.14、CPU FP32、4 线程。模型需预先放到本机。下列命令中的目录应指向 [Qwen2.5-0.5B-Instruct 指定快照](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775)，包含模型、配置及分词器。依赖安装可能联网，执行模型时只从该目录加载。模型权重不随代码发布。使用独立虚拟环境，和原来的 Qwen3-VL 分开。

```sh
python3.12 -m venv .venv-plchange
export PYTHON="$PWD/.venv-plchange/bin/python"
"$PYTHON" -m pip install -r scripts/agent-requirements.txt
export MODEL_DIR="$HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/7ae557604adf67be50417f59c2c2f167def9a775"
export HF_HUB_OFFLINE=1
R=$(mktemp -d)
for protocol in open guarded rotated words words-rotated; do
  bash scripts/run_dev.sh "$R/$protocol" "$protocol"
  "$PYTHON" -m plcbench.records "$R/$protocol-bundle" --export-from "$R/$protocol"
done
"$PYTHON" -m scripts.swap_mixer "$R/mixer"
"$PYTHON" -m plcbench pack "$R/mixer" "$R/task"
"$PYTHON" -m plcbench run "$R/task" "$R/agent" --model "$MODEL_DIR" --protocol guarded
"$PYTHON" -m plcbench replay "$R/task" "$R/agent"
```

每个协议从相同 24 个开发任务开始，每题一次，预算 12 步，包含提交。未指定 --model 时只运行参考程序。五个协议的区别和已观察到的局限见[验证报告](../evidence/README.md)。模型按每步候选动作的 token 分数贪心选取，不能执行任意代码。工具自动绑定参数、生成证据文件。只把规范化程序和可见的操作反馈发给模型。模型看不到源分组、题号、标准答案、参考报告或评分反馈。

每个 episodes.jsonl 的一行包含 run、trace、report、score 和 hashes。按 run.id 对应上游材料，run.task 绑定任务版本，trace 依次记录输入参数、返回值、可选 token 的分值和选择，prompt 可由 plcbench/model.py 的 menu 重建。重新推理受软硬件数值差异影响。离线回放只复核已记录决策与后续执行的一致性。评分器使用与仿真共享的语义引擎，另有上游标签和反例的交叉测试。
