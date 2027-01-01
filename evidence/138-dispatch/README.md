# Exp138 · 按实际读数继续补测

[命令实现](../../plcbench/verification/dispatch.py) · [全部第二步](paths.jsonl.gz) · [抽样交互](campaigns.jsonl.gz) · [无解](unresolved.jsonl.gz) · [矛盾回报](contradiction.jsonl) · [验证](checks.txt)

```sh
python3 -B -S -m plcbench.verification.dispatch
python3 -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000000
python3 -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000111
python3 -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000111 125-ready-high-fall:224=00000000011
```

默认取 Exp135 的受限四块案例。动作中的 `test` 是标识，`signals` 给出输入字，`times` 是每拍时刻（ms），`cut` 为切后首拍下标，按 `reads` 的顺序填写二进制报告。返回 `request` 时继续，`identified` 时只剩一种归因。`unresolved` 是已有菜单无法区分，`inconsistent` 是收到的报告超出假设。工具不联网、不写设备。切换任务或策略后要从空历史开始。

`--batch previous|third|fourth|source` 与 `--list` 配合列出可选 `--key`。`--algorithm auto|fixed|feedback` 选择混合读数菜单内的算法。`--uses` 表示一次预计算的复用次数。`--fee` 是每单位求解工作收多少千分点，默认 1。`standalone_millipoints` 为各自单独运行的总费用，`portfolio_millipoints` 为付两者开销再选执行费最低者的费用。`auto` 使用已存结果选择单独运行最低项，不能当作未知工程的免费预判。

复核 378 个首、次轮合法报告组合和 852 条按候选取最坏剩余集合的路径。111 条未决记录含按算法重复，不能视为独立任务数。可从[干净快照](clean-122_138.txt)复核，另有 [Exp108–121b](clean-108_121.txt) 和 [Exp97–107b](clean-97_107.txt) 的旧集记录。
