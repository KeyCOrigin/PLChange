# Exp30 · 用声明式规格接入工程

旧策略冻结在 [3380630](freeze.json)。在根目录运行 `python3 -B -m scripts.check_portable` 可离线复核[原件摘要、逐项结果和拒绝样例](checks.json)。本轮 9 个工程均可在新目录按字节恢复。13 张旧变更单的原行为和新行为在 34,192 组输入、状态与版本组合上和原手写函数一致。15 张变更单在未修改的工程上都能产生反例。单元测试见 [tests.log](tests.log)。

[新增工程](../../fixtures/portable/sequence)取自已见仓库的[另一个工程](https://github.com/HaithemJebali/sps-kontaktplan-openplc/tree/f3b8b37d456335efb0edb52a261362213e60812b/projekte/a04_reihenfolge)，保留 [MIT 许可](../../fixtures/portable/LICENSE)。两张新变更单均由我们设计。第一梯级使用上一拍的两个寄存器，若错误地读取本拍值，原件校准就会失败。这是开发样例，不计跨仓首测。

```sh
python3 -B -m plcbench.portable fixtures/portable/sequence fixtures/portable/sequence.json /tmp/plchange-fresh
```

输出目录必须不存在。参照 [sequence.json](../../fixtures/portable/sequence.json) 填写来源、程序摘要、外部位、原始逐拍方程及任务覆盖项。方程按数组顺序计算，支持布尔运算、相等和不等，`prev.x` 读取上一拍。不可调用函数。完整验收从初始状态和所有保持位取值出发，遍历可达状态对。当前限单个 20 ms 循环任务、布尔量及 R_TRIG。规格仍由人填写，导入器无法自行推断业务意图。

[极小调用](smoke.json)使用相同的 OK 指令。Qwen 和 DeepSeek 返回预期文本，另外两个请求返回 403。未推断具体地区或账号原因。只保存请求内容、成功与否、服务商和用量，不存请求头。
