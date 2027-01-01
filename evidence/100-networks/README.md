# Exp100  ·  跨仓接线片段首测

清单冻结在 bd2435d，验证器冻结在 47bb094，原始结果在 54ebf14。[首测规则](../../docs/exp100-protocol.md)和[去重范围](../99-intake/README.md)在读取本文所列代码前确定。候选中有工程、库、教学与演示项目，不能视作随机抽样或现场数据。

- 233 个文件全部校验 Git 对象。153 个仓库里有 11 个可测，233 个文件里有 13 个可测，得到 17 个不同双块结构。剩下 220 个文件按文件级日志依次分为 103 个声明数不足二、19 个调用计数不足二、98 个其余拒收。前两项包括解析未完成，不能据此断言原文件缺少功能块。
- 共 426 组输入，每组原件、重置上游、重置下游各执行一次。Python 与 MATIEC 对两块每一拍的 Q 都一致。74 组有至少一种重置导致下游 Q 改变，涉及 15 个结构和 9 个仓库。两种重置各命中 48 组，存在重合。发现差异不等同于违反工程需求。
- 只执行提取的布尔连接。工程外部条件、调度、初态与变更均由实验指定。两个执行器共用抽取，不能排除共同的抽取偏差。下表链接为公开版本，括号为程序单元内行号。没有收录上游文件正文。

[覆盖与拒收](result/coverage.jsonl.gz) · [分歧和执行不一致](result/failures.jsonl.gz) · [全部输入和轨迹](result/results.jsonl.gz) · [逐文件解析日志](extraction/inventory.jsonl.gz) · [复核](checks.txt)

| 公开来源 | 结构编号前缀和位置 |
| --- | --- |
| [DoubleCouponDay/wpf-modbus-arduino](https://github.com/DoubleCouponDay/wpf-modbus-arduino/blob/cf7ea277832d674be67c894fbd4ac4f883da8777/motor-driver/structured_text_attempt.st) | 8f2666 (21,22) |
| [eduardojvieira/ZPLC](https://github.com/eduardojvieira/ZPLC/blob/b247238e3268c487fd42b1ac9d563a7236ba71b1/packages/zplc-ide/projects/kitchen_sink/src/sequencing.st) | 87dbe9 (41,44) |
| [Etersoft/uniset2](https://github.com/Etersoft/uniset2/blob/b552cf6b149daaccf6f72d31fb7d3b8f245bce38/extensions/JScript/examples/hvac.st) | e41740 (70,71)、b28ded (77,78) |
| [FREEZONEX/ia2](https://github.com/FREEZONEX/ia2/blob/657d058515fc4703317f6cc959fd45164904e7e6/crates/st/examples/workloads/cycle.st) | 133e87 (5,6) |
| [FREEZONEX/ia2](https://github.com/FREEZONEX/ia2/blob/657d058515fc4703317f6cc959fd45164904e7e6/examples/native_st/pous/main.st) | 0b0e83 (5,6) |
| [it-npc/logicbox](https://github.com/it-npc/logicbox/blob/792c824d642c6a54b19437c7fb0c6313d1b39471/st/examples/01-oscillator.st) | 4dd225 (14,17) |
| [kinsamanka/openplc-stm32-freertos](https://github.com/kinsamanka/openplc-stm32-freertos/blob/d56bbf6c22ca6372dce052636bdb5a09d5e0d68d/plc_prog.st) | dba0bc (44,45)、19aa8e (49,50) |
| [mateushash/saw_trap_project](https://github.com/mateushash/saw_trap_project/blob/312195e881a95e2d8bea7621dbe2987ab75198a3/plc/build/plc.st) | 84cd46 (127,128) |
| [muratbilge/STBud-for-TwinCAT](https://github.com/muratbilge/STBud-for-TwinCAT/blob/c85e0a95c6de6b81155fd76bdbdefa30c079476f/samples/SampleSTFiles/TimeDateLiterals.st) | 972dbb (14,15) |
| [ps-interactive/ot-labs-scada](https://github.com/ps-interactive/ot-labs-scada/blob/3d15998dd20dc41cb1e68d08062cc4e607772a62/tank-level-control.st) | 0aa9f2 (21,22) |
| [uwe-cyber/uwe-cyber.github.io](https://github.com/uwe-cyber/uwe-cyber.github.io/blob/1f93ac38ecf6bcbc1dd819771c1c313e7e7206be/cpss/resources/files/Bakery.st) | 89c924 (164,165) |
| [uwe-cyber/uwe-cyber.github.io](https://github.com/uwe-cyber/uwe-cyber.github.io/blob/1f93ac38ecf6bcbc1dd819771c1c313e7e7206be/cpss/resources/files/WaterTreatment.st) | f75a4a (64,65)、3895cb (67,68)、af5204 (71,72) |
| [weingrill/RoboTel](https://github.com/weingrill/RoboTel/blob/8acf3760c48b165a99844a8cafd1006fc851ccf5/TwinCAT%20RoboTel/TwinCAT%20RoboTel/RoboTelRuntime/POUs/Environment.TcPOU) | cfc5e3 (73,74) |
