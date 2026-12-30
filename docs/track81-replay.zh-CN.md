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
