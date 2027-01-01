# Exp121b · 反馈带来的节省有多大

[同一压力方案](../../docs/exp121-protocol.md) · [固定最优解](fixed.jsonl.gz) · [完整反馈表](controllers.jsonl.gz) · [重放命令](../../plcbench/verification/heartbeat.py) · [验证记录](checks.txt)

将 Exp121 的原生输出直接逐位翻转，独立于第一轮编码器按八位字符串比较相容报告。每组都验证了 990 对预定动作的混淆见证。固定试验允许按任意顺序运行，同一对相反假设若每次都有共同报告，预定组合就无法区分。每轮都有独立的一位错误预算，重复同一动作不能补救这样的碰撞。

| 参数域 | 45 个单动作中可行 | 990 对中可行 | 14,190 个三动作集合中可行 | 固定最少 | 反馈最坏 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20、40、60 ms | 0 | 0 | 2 | 3 | 2 |
| 上述三点及各自 ±1 ms | 0 | 0 | 2 | 3 | 2 |
| 20 至 60 ms 每个整数 | 0 | 0 | 1 | 3 | 2 |

默认使用第三组，先以 7 ms 和输入字 3 运行 16 拍。收到的切后八拍记录按 `Q0 + 2×Q1 + 4×Q2` 表示，Q0、Q1、Q2 分别来自上升沿、下降沿、导通延时。305 种可行首轮报告里有 15 种需要第二次试验。这是可能报告的数量，不能按均匀出现计算平均试验次数。未预期的报告返回矛盾。

```sh
python3 -B -S -m plcbench.verification.heartbeat
python3 -B -S -m plcbench.verification.heartbeat 00000000
python3 -B -S -m plcbench.verification.heartbeat 00000004
python3 -B -S -m plcbench.verification.heartbeat 00000044
python3 -B -S -m plcbench.verification.heartbeat 00000000 04440000
```

三个中间例子都保留第 0、2 号块两种可能，但隐含的计时值范围不同，所以第二次分别要用 20、14、7 ms。最后一个例子识别为上升沿检测器。该演示只查仿真表，不连接设备。
