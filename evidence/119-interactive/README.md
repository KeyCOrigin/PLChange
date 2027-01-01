# Exp119 · 逐次读取结果，选择下一次补测

[预案](../../docs/exp119-protocol.md) · [命令实现](../../plcbench/verification/strategy.py) · [策略与交互记录](policies.jsonl.gz) · [未决](failures.jsonl.gz) · [复核](checks.txt)

运行下例会依次得到全零试验、保留第 0 和 2 号块后执行全一试验、最终识别第 0 号块。每次执行都从已给的记录重建候选，不联网或写入设备。

```sh
while IFS= read -r request; do
  printf '%s\n' "$request" | python3 -B -S -m plcbench.verification.strategy
done < evidence/119-interactive/example.jsonl
```

输入需要具体实例 `key`。用 `batch` 选择 `recent` 或 `previous`，`extra` 指每次最多追加的内部 Q 位数，默认 0。`extended=true` 允许第二批使用 Exp117 额外核过的候选。返回 `request` 时，`signals` 是从 0 起每拍输入字，`times` 为毫秒，`cut` 是切后首拍的下标。按照 `reads` 的顺序把实测二进制串记成 `{"test":"动作编号","bits":"读数字符串"}`，追加至 `history` 再运行。`inconsistent` 代表读数不在允许集合中，`unresolved` 保留无法排除的重置对。仅用于能够冷启动复现同一未知重置的局部模型，已指定参数，每次允许单点时刻偏移和一位读错。

| 每次除下游外可加读 | 上批原菜单 67 | 后批原菜单 68 | 后批加 Exp117 方案 68 |
| --- | ---: | ---: | ---: |
| 0 位 | 15 | 30 | 34 |
| 1 位 | 46 | 49 | 55 |
| 2 位 | 51 | 52 | 60 |
| 不限内部 Q | 54 | 52 | 65 |

先最小化最坏补测轮数，再最小化最坏总附加位数。对任一动作，若某对重置仍共享响应，最坏情况下必须保留这对。只有两个候选时需一次分开该对。三个候选时，首轮要么成功，要么只剩一对，要么存在同时保留三者的响应，最后一种不能保证最坏进展。因而保留每种可区分对集合的最便宜动作，并额外搜索能消除三者共同响应的最低代价动作。对 36 个小表与逐子集穷举核对。结论限于列入的动作菜单。已见模板、不同假设参数形成的实例不当成独立新工程。
