# Exp127 · 第三批策略首测

[原生时序](capture/native.jsonl.gz) · [策略](result/policies.jsonl.gz) · [未决](result/unresolved.jsonl.gz) · [复核](checks.txt)

16 个具体实例、12,276 组时序。读所有块输出可解 11/12，其中两个命名参数模板均可解，源代码给值且新拓扑为 3/3。仅末级可解 4/12。全读固定与反馈的最坏次数合计均为 12，命名参数层均为 3。两种算法按混合观测加权的最坏执行费用合计均为 153,070。相同参数未知且新拓扑这一层没有样本。合成压力见 [Exp136](../136-topologies/README.md)。
