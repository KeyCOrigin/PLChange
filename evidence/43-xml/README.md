# Exp43 · 五仓 XML 冻结首测

[材料](../../fixtures/cross43/sources.json)含公开工程、演示与测试夹具。预留 9 份 XML，8 份与锁定版本相符。open-ab 的窑炉演示与原定 blob 不符，未替换。另有 2 份缺少可生成任务的网络。6 份可用文件覆盖全部 5 仓，按[预定规则](design.md)选出 9 题。工作视图中缺失的 negated 视为 false，4 份有补齐，其中 2 份入选。原件单独保留。只验证线圈或引脚前的布尔子网。模型收到匿名局部信息及已测反馈，提交指令后本地编辑 PLCopen XML 并重读。目标通过合成极性变更生成，整机行为未验证。

| 六步上限 | 通过 / 9 | 新结构通过 / 5 | 写入 | 补测输入 | 模型调用 |
|---|---:|---:|---:|---:|---:|
| 枚举首项 | 6 | 3 | 22 | 0 | 0 |
| 可见测试规则 | 9 | 5 | 13 | 0 | 0 |
| 最多补测两个输入 | 9 | 5 | 10 | 9 | 0 |
| 动态分配 | 9 | 5 | 12 | 2 | 0 |
| Qwen | 6 | 2 | 10 | 23 | 31 |
| DeepSeek | 2 | 1 | 2 | 26 | 51 |

| 仓库 | 任务数 | Qwen 通过 | DeepSeek 通过 |
|---|---:|---:|---:|
| adamsrnmsu/ferrofire | 2 | 1 | 0 |
| arunvenkatadri/rungstone | 1 | 1 | 0 |
| johannesPettersson80/codesys-mcp-toolkit | 2 | 1 | 1 |
| siegzeon0079/open-ab | 2 | 2 | 0 |
| tavysmikael/plc-conveyor-automation | 2 | 1 | 1 |

相对 Exp31、Exp36 已选任务，5 题结构未见，另 1 题结构已见但目标不同，3 题结构与目标都已见。首测费用共 0.004282802 美元。规则、限制补测、动态分配三组每仓全过。后续的[拒绝后接管](../46-recovery/README.md)只算回归。

[入组与排除](intake.json) · [逐题来源和重复标记](tasks.json) · [全部原始动作](runs/) · [动态策略](adaptive.jsonl.gz) · [封存指纹](seal.json)。离线复核 `python3 -B -m scripts.new_sources`。
