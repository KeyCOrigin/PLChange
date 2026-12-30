# 反例构造与多轮修复复现

在仓库根目录用 Python 3.12 执行。仅重验存档不需要任何模型或网络。

```sh
python3 -B -m scripts.check_iterations
python3 -B -m scripts.verify_local > verify.json
```

第一条重建测试分支、模型可见选项和决策、仿真、补丁与失败反馈。第二条还会重做早期实验的核查并执行单元测试。日志中的模型分值用于复核记录的选择，不会重新跑模型。若使用 Git，建议把 verify.json 放入 .plchange-evidence 或临时目录。

## 真正重新运行本地模型

沿用[小模型环境](track81-replay.zh-CN.md)和同一个本地快照。每次指定新目录，避免覆盖此前的失败记录。已有环境可直接运行以下命令。

```sh
export PYTHON="$PWD/.venv-plchange/bin/python"
export MODEL_DIR="$HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/7ae557604adf67be50417f59c2c2f167def9a775"
D=$(mktemp -d)
bash scripts/run_agent.sh "$D/full"
```

只跑 p067 时使用同一环境。也可以将 source 替换为自己准备的 [XML 工程目录](track81-replay.zh-CN.md)。

```sh
"$PYTHON" -m plcbench example 2b1b9a723b0d35a5 "$D/source"
"$PYTHON" -m plcbench pack "$D/source" "$D/task"
bash scripts/run_agent.sh "$D/one" "$D/task"
python3 -m plcbench.patches "$D/one/discovery" "$D/one/repair" "$D/one/patches" --package "$D/task" --check
```

单包模式按传入的工程版本重验，无内置独立转移表，secondary 为 0。固定试验集使用归档表或独立的样例方程。没有找到反例的运行只生成 discovery，不能据此推断输出永远一致。数据和模型不会上传。实验采用本地 CPU、FP32、4 线程、一步一个受限 token，只有一个候选时跳过模型。旧配置的解码描述沿用 letters，实际可选 token 包括数字及单词，详细选项以 decisions 为准。

## 对照方法

固定套件含 24 个开发方向、5 个事先已知的延迟回归、3 个有明确来源的自建样例。每种配置各一次。每条轨迹从全零起点开始，历史非空，模型只能看到规范化程序、已观察反馈和可用动作。建包环节检查冷启动适用性，构造反例时不调用全量搜索或读取标准答案。评估端仅在发现阶段结束后核验。模型不读评估标签。

1. 发现阶段使用 `python3 -m plcbench.discover 目录 --mode agent --budget 12 --model "$MODEL_DIR"`。为复现旧对照，可把 agent 改为 blind 或 feedback。blind 固定 1 拍历史和 6 拍未来，feedback 由控制器根据状态差异选分支，agent 在可行分支之间再由模型决策。history 和 before 分别尝试较早和最近的历史，extend 和 retry 分别试最近和较早的切换后分支。模型每次选择一个尚未在该节点试过的输入。已重复的状态不扩展，两个新版实例状态合流后停止延长该分支。输入数值编码使用 0 到 9 和 a 到 v，最低位为首个输入。
2. 修复使用 `python3 -m plcbench.repair 发现目录 新目录 --grammar boolean --budget 8 --model "$MODEL_DIR"`。先重放发现目录，再取真正观察到的反例。literal 只允许常量、复制和取反。boolean 还支持两个不同变量的与、或、异或。每次仅修改一条内部位赋值，所有右值读取同一旧快照。没有列出的同名位保留，新增位默认清零。不能覆盖外部输出、改变程序或修改验收条件。候选必须符合到目前为止所有观察到的目标位值，最多列出 10 个。这一筛选偏保守，可能排除内部状态不同但输出等价的修复。
3. 逐轮重新模拟已有错误，然后遍历所有可达状态。如果又找到分歧，只将首个失败例作为新反馈。预算耗尽和找不到符合条件的表达式都会保留轨迹，artifact 为空。省略 --model 即为按顺序选择第一个候选的对照。
4. 用 `python3 -m plcbench.patches 发现目录 修复目录 新目录` 导出通过的映射，增加 --check 可核对已生成的清单。--package 指定自有任务时，每步都需要传入同一个目录。

这些映射只描述离线布尔模型的切换语义，未验证硬件、厂商运行时、调度抖动或安全联锁。所有实验均在本地开发分支上运行。
