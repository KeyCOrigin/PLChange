# PLChange · 变更验证

本分支沿用上游 v1 和原评测入口。确定性验证和已有模型分数的复核只需 Python 3.11 及以上版本的标准库。重新运行模型需要本地权重和推理环境。

```bash
python3 -B -m unittest discover -s tests
python3 -B -m plcbench.verification
python3 -B -m plcbench.verification --id 2b1b9a723b0d35a5
```

第一条运行测试。第二条从上游归档重建 T2 的 104 个更新方向，预期为 85 个保持、12 个风险、7 个拒绝。第三条重放 p067 的反例，切换后第六拍输出 X 为 1，参考路径为 0。计数衡量验证流程的一致性，不代表模型成绩。

## 周期推理难度审计

[Exp83–84c 团队报告](benchmark-audit.zh-CN.md)汇总 T2 单拍漏检、功能块参数留出、顺序压力与重置截断反例，含逐题记录及五轮复算入口。

[Exp85–90 团队报告](exp85-90.zh-CN.md)汇总两个本地模型的首测、换问法与换位置的对照，以及自动选择状态字段和最短重放历史的结果。附逐题错例及离线复算入口。

[Exp91–96 团队报告](exp91-96.zh-CN.md)覆盖 MATIEC 原生复核、计时抖动、未知起点、补测选位、读数故障和本地模型协同。运行 `sh scripts/recheck_91_96.sh` 可复查已保存的全部新结果。下例对同一段记录先保留未知初态，再补读内层沿记忆，预期分别返回 `unknown` 和 `risk`。

```bash
python3 -B -S -m plcbench.verification.observe --id 0446447a77412295 --q 0
python3 -B -S -m plcbench.verification.observe --id 0446447a77412295 --q 0 --read m=0
```

[Exp97–107b 团队报告](exp97-107.zh-CN.md)整理了时间不确定性、真实双块接线的跨仓首测、两个本地模型的假设生成与额外观测选择。运行 `sh scripts/recheck_97_107.sh` 可离线复算。用下面的命令重放切后输出相同、需保留切前记录的例子。

```bash
python3 -B -S -m plcbench.verification.reset_history < evidence/107b-history/example.jsonl
```

[Exp108–121b 团队报告](exp108-121.zh-CN.md)汇总七组历史未决记录、第二批跨仓首测、最少额外观测与按反馈补测。用 `sh scripts/recheck_108_121.sh` 离线复算。下面的例子会依次要求第一轮试验、根据第一轮读数选择下一次试验，最后定位到上升沿检测器。

```sh
python3 -B -S -m plcbench.verification.heartbeat
python3 -B -S -m plcbench.verification.heartbeat 00000000
python3 -B -S -m plcbench.verification.heartbeat 00000000 04440000
```

[Exp122–138 团队报告](exp122-138.zh-CN.md)区分跨仓首测和回归，比较固定计划与反馈树在实际接线和输入约束下的补测次数、观测量、模拟时长和求解开销。用 `sh scripts/recheck_122_138.sh` 离线复算。以下两种首轮回报分别选择 334 ms 与 125 ms，后者还需要三位内部读数。

```sh
python3 -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000000
python3 -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000111
```

[Exp139–166 团队报告](exp139-166.zh-CN.md)整理跨文件计时恢复、可达输入与主动补测选择。[方法和复现](exp139-166-methods.zh-CN.md)列出两批零入选盲测、工位回归、合成反例与成本边界。以下入口只读取已封存轨迹，在求解前决定是否按反馈分支，并独立复核所选方案。

```sh
python3 -B -S -m plcbench.verification.preflight --case gated.ready --audit
python3 -B -S -m plcbench.verification.preflight --case gated.all --audit
sh scripts/recheck_139_166.sh
```

## 可以单独复核的功能

- [公共层](../plcbench/core)只解析布尔梯级、执行单拍、读入无标签任务和解释切换赋值。模型决策与评测不在这一层。
- [程序验证](../plcbench/verification/logic.py)从非空共同输入历史到达的状态对出发，比较继承旧状态的新版和一直运行的新版。若移除内部线圈，按 v1 规则拒绝。有限深度没有发现反例时需要检查 `closed`，搜索超限或无法解析时不得推断为保持。
- [迁移验证](../plcbench/verification/migration.py)先复测历史失败，再穷尽剩余状态对。[独立复核](../plcbench/verification/crosscheck.py)使用 v1 归档的编译转移表，以深度优先搜索核对 97 个已接受方向。p067 的错误赋值可通过一条反例，但会在另一条历史下失败。
- [时序监测器](../plcbench/verification/timing.py)复用 Exp40–41 的离散监测器。三种模式分别检查连续、累计、边沿次数。216 个单字段扰动中有 36 个通过冷启动检查，切换验证可检出全部 216 个。这是合成对照，不能外推到现场设备。

## PLCopen 工程材料

[局部任务生成器](../plcbench/verification/corpus.py)保留 Exp31 的接线复核、生成、结构去重和源文件校验。`generate(raw, failures)` 逐个返回候选任务、解析结果和参考编辑。`certify` 在修改后的 XML 上重新读线。每个布尔网络只考虑独立的入口值，不能从局部等价推断工程可达性或在线更新安全性。单元测试使用上游包自带的 XML。

复查旧版 168 道局部题时，可将冻结提交的 `fixtures/feeds` 提取到独立目录，再调用 `materialize(source, output)`。参数是包含 `sources.json` 的本地目录和新输出目录，均为 `pathlib.Path`。日常测试无需这些材料。

## 跨拍状态与主动补测

[Exp167–201 团队报告](exp167-201.zh-CN.md)分别列出两批跨仓盲测、补依赖回归和历史生产线的延迟压力测试。[方法与复现](exp167-201-methods.zh-CN.md)说明检测范围与计费假设。[逐轮索引](exp167-201-index.md)可以查到失败轨迹。

```sh
python3 -B -S -m plcbench.verification.scancheck --demo stable --audit
python3 -B -S -m plcbench.verification.scancheck --demo vary --audit
sh scripts/recheck_167_201.sh
```

## 范围与来源

本程序只覆盖仓库描述的布尔子集和离散监测器。命令行只读本地归档或指定目录，不连接 PLC。跨拍依赖和影响分析覆盖选定的局部程序，尚未验证整机。

从 [24f24e1](https://github.com/KeyCOrigin/PLChange/tree/24f24e105c6ae3057ddc39762fadc78c3cab2db5) 的 logic、workspace、migration、crosscheck 和 timing 分功能提取。原始实验轨迹、工具调用和模型研究保留在 `archive/aokiuuz-exp0-82`。合并 Agent 线时可用 `Analysis(job).replay(prefix, suffix)` 独立复查其反例，用 `Checker(job, "boolean").test(mapping, regressions)` 检查迁移赋值。
