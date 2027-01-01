# Exp107b · 为重置归因多保留几拍

[方案](../../docs/exp107b-protocol.md) · [独立工具](../../plcbench/verification/reset_history.py) · [每组最短长度与相反轨迹](history.jsonl.gz) · [仍分不开](remaining.jsonl.gz) · [重名错误记录](first-check.txt) · [复核](checks.txt)

按 88 条未决时序，保留切后八拍的完整双块 Q，逐拍向前追加连续记录。历史长度 0 表示无需额外记录。读数错误指整段保留记录里至多一位翻转。最短长度通过距离和逐位翻转两种方法交叉核对。

| 读数假设 | 无需额外记录 | 追加 1 拍 | 追加 3 拍 | 追加全部 8 拍仍未决 |
| --- | ---: | ---: | ---: | ---: |
| 全对 | 87 | 1 | 0 | 0 |
| 至多一位错 | 72 | 8 | 1 | 7 |

`e41740` 在读数可靠时补 `q1@7` 即可。允许错一位时，要使两类记录至少相差三位，最少需再保留三拍连续双块输出。最短连续长度与任意选择的位数是两个指标。两类原始轨迹单独见 [example.jsonl](example.jsonl)，从仓库根目录复现。

```sh
python3 -B -S -m plcbench.verification.reset_history < evidence/107b-history/example.jsonl
```

第一次测试暴露了文件命名冲突。新命令已独立命名，原 Exp87 文件与起始版本一致，旧实验摘要已重新核对。
