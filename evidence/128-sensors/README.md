# Exp128 · 逐位选择与限菜单对照

[预案](../../docs/exp128-130-protocol.md) · [全部方案](policies.jsonl.gz) · [优势消失](lost_gain.jsonl.gz) · [复核](checks.txt)

仅复查 Exp125 中两个有执行费优势的案例。读全体末级输出，附加内部 8 拍可选全部 256 个子集。每组仍最坏需要两次试验。

| 来源 | 原菜单固定 / 反馈 | 开放全部子集 | 加读位数固定 / 反馈 |
| --- | ---: | ---: | ---: |
| [e71dab 交替定时器](https://github.com/BhnAnkerAndersen/Building-Blocks-Library/blob/66ead53010626a476d53dd23e00c5b6ec175cd53/BuildingBlocks/POUs/FB_ClockPulsOnOff.TcPOU) | 2730 / 2690 | 2570 / 2550 | 3 / 2 |
| [de8696 脉冲发生器](https://github.com/LeventSA/Hedeby.Net/blob/0200fbbfd3c8fa02d4db128df17a005466fa54d0/Modbus%20TCPIP%20for%20SIMOTION/ModbusTCPClient.st) | 2435 / 2395 | 2395 / 2375 | 4 / 3 |

前者只取使能分支，后者原时间由频率计算。赋值均沿用事前假设域。参数已知、不读错、观测免费时均无差距。若每次可换配置则两者都未决。仅去时刻偏移时，第一例固定和反馈都能一次定位，第二例仍差 20 点。
