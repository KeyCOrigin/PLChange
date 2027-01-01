# Exp109 · 已知收到哪条日志后，最少再读什么

[预案](../../docs/exp108-110-protocol.md) · [最坏代价求解器](../../plcbench/verification/active.py) · [决策证书](decisions.jsonl.gz) · [非独立读数](violated_independence.jsonl.gz) · [超预算错误](two_errors.jsonl.gz) · [复算](checks.txt)

每个世界只保留它能预测的观测。求解器递归选择使『本次价格加最坏子分支』最小的观测，同时求预先固定观测集合的最小覆盖，保留冲突见证。观测价格均取 1。相同读数不重复计入独立信息。80 个小型随机表另用穷举核对了加权最优解。

32 条歧义日志均只需 1 位可信副本输出。30 条选 `backup.q0@8`，2 条选 `backup.q0@9`。预先根据结构和输入选位同样足够，即使不看原日志，这 7 组也各只需一位。本组没有观察到分支适应的额外收益。最均衡划分的贪心方法有 4 条最坏需两次。只固定首拍漏掉 2 条。

若取同一损坏文件的读数冒充独立备份，32 条都可构造错误确定结论。按不同重置、真实输出字和损坏字去重，在实际两位出错却假设至多一位时，另有 333 个错误确定的例子。这些是违反假设的压力对照。

```sh
python3 -B -S -m plcbench.verification.active_logs < evidence/109-selection/example.jsonl
```

将返回的 `read` 对应读数填到输入对象的 `given` 字典再次执行。`sources` 可限制为 `["time","original"]`，若没有可靠备份必须去掉 `backup`。`identified` 仅表示给定观测与故障预算下的重置对象唯一。
