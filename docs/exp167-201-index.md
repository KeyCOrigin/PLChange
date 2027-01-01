# Exp167–201 逐轮证据

[团队结论](exp167-201.zh-CN.md) · [方法和复现](exp167-201-methods.zh-CN.md)

| 实验 | 主题 | 结果或检查目的 | 证据 |
|---|---|---|---|
| [Exp167](../evidence/167-baseline/README.md) | 重放旧提取器 | 108 仓的直线窗口没有入选片段。 | [记录](../evidence/167-baseline/result/no_slices.jsonl.gz) · [验证](../evidence/167-baseline/checks.txt) |
| [Exp168](../evidence/168-syntax/README.md) | 识别结构化控制流 | 59 个含计时器的单元中有 50 个能恢复语句结构。 | [记录](../evidence/168-syntax/result/failures.jsonl) · [验证](../evidence/168-syntax/checks.txt) |
| [Exp169](../evidence/169-cones/README.md) | 追踪状态与输出 | 旧集主组 5 个、寄存器回路 4 个。 | [记录](../evidence/169-cones/result/rejected.jsonl.gz) · [验证](../evidence/169-cones/checks.txt) |
| [Exp170](../evidence/170-calibration/README.md) | 独立工位校准 | 49,972 条路径一致，记录同拍触发后清零的影响。 | [记录](../evidence/170-calibration/result/mutants.jsonl.gz) · [验证](../evidence/170-calibration/checks.txt) |
| [Exp171](../evidence/171-extended/README.md) | 跨文件与宽网络 | 保留 10 个定时器的完整依赖，不拆为重复的主组题。 | [记录](../evidence/171-extended/result/tasks.jsonl.gz) · [验证](../evidence/171-extended/checks.txt) |
| [Exp172](../evidence/172-line/README.md) | 四个输出消融 | 三条路径能影响后续记录。 | [记录](../evidence/172-line/result/witnesses.jsonl) · [验证](../evidence/172-line/checks.txt) |
| [Exp173](../evidence/173-freeze/README.md) | 冻结提取器 | 512 个受控组合都与预期一致。 | [记录](../evidence/173-freeze/result/lock.json) · [验证](../evidence/173-freeze/checks.txt) |
| [Exp174](../evidence/174-waveforms/README.md) | 双运行时重放 | 留存时钟变化和三类语义消融。 | [记录](../evidence/174-waveforms/result/cases.jsonl) · [验证](../evidence/174-waveforms/checks.txt) |
| [Exp175](../evidence/175-routes/README.md) | 回归预测 | 方案与本地模型回答先封存。 | [记录](../evidence/175-routes/frozen/decisions.jsonl.gz) · [验证](../evidence/175-routes/checks.txt) |
| [Exp176](../evidence/176-replay/README.md) | 回归精确核价 | 主组两个通道各定位 2/5，题目不同。 | [记录](../evidence/176-replay/result/outcomes.jsonl) · [验证](../evidence/176-replay/checks.txt) |
| [Exp176b](../evidence/176b-channels/README.md) | 观测通道和错误位数 | 可选择通道时主组解出 3/5。 | [记录](../evidence/176b-channels/result/contrast.jsonl) · [验证](../evidence/176b-channels/checks.txt) |
| [Exp176c](../evidence/176c-bound/README.md) | 固定策略价格下界 | 收紧小规模固定方案的下界，重放两处漏判。 | [记录](../evidence/176c-bound/result/failures.jsonl.gz) · [验证](../evidence/176c-bound/checks.txt) |
| [Exp176d](../evidence/176d-refine/README.md) | 重新检查两步方案 | 三次提前停止得以修正，四位置合成测试仍有九例次优。 | [记录](../evidence/176d-refine/result/witnesses.jsonl.gz) · [验证](../evidence/176d-refine/checks.txt) |
| [Exp177](../evidence/177-intake/README.md) | 首批来源锁定 | 51 页元数据，读取前锁定 78 仓和 786 个文件。 | [记录](../evidence/177-intake/plan/projects.jsonl) · [验证](../evidence/177-intake/checks.txt) |
| [Exp178](../evidence/178-blind/README.md) | 首批盲测提取 | 3 仓入选 4 个片段。 | [记录](../evidence/178-blind/result/misses.jsonl) · [验证](../evidence/178-blind/checks.txt) |
| [Exp179](../evidence/179-blind-waveforms/README.md) | 首批双运行时 | 4 个一致，3 个未激活。 | [记录](../evidence/179-blind-waveforms/result/inactive.jsonl) · [验证](../evidence/179-blind-waveforms/checks.txt) |
| [Exp180](../evidence/180-blind-routes/README.md) | 首批本地预测 | 不向模型提供精确价格。 | [记录](../evidence/180-blind-routes/frozen/decisions.jsonl.gz) · [验证](../evidence/180-blind-routes/checks.txt) |
| [Exp181](../evidence/181-blind-replay/README.md) | 首批盲测核价 | 只有辅组的一个片段在拍末观测下可解。 | [记录](../evidence/181-blind-replay/result/outcomes.jsonl) · [验证](../evidence/181-blind-replay/checks.txt) |
| [Exp182](../evidence/182-scope/README.md) | 样例排查 | 4 个中有 3 个路径指向样例或测试。登记补充检索。 | [记录](../evidence/182-scope/result/cases.jsonl) · [验证](../evidence/182-scope/checks.txt) |
| [Exp183](../evidence/183-initial/README.md) | 启动初值干预 | 逐位改变三个静默片段的初值，仅启动位能激活。 | [记录](../evidence/183-initial/result/interventions.jsonl) · [验证](../evidence/183-initial/checks.txt) |
| [Exp184](../evidence/184-depth/README.md) | 策略深度与状态预算 | 新种子的 145 个可解合成实例在四步、64 状态条件下均最优。 | [记录](../evidence/184-depth/result/seeds.jsonl) · [验证](../evidence/184-depth/checks.txt) |
| [Exp185](../evidence/185-phase/README.md) | 长轨迹干预 | 在 183 个时点与周期组合中，拍末 Q 对复位均无可见差异。 | [记录](../evidence/185-phase/result/influence.jsonl) · [验证](../evidence/185-phase/checks.txt) |
| [Exp186](../evidence/186-uncertainty/README.md) | 复位时点压力 | 一个旧工程的 135 个模拟配置，稳定未知条件下漏判 47 个。 | [记录](../evidence/186-uncertainty/result/failures.jsonl) · [验证](../evidence/186-uncertainty/checks.txt) |
| [Exp187](../evidence/187-intake/README.md) | 补充来源锁定 | 排除先前登记对象和明显样例，锁定 99 仓、1,251 个文件。 | [记录](../evidence/187-intake/plan/projects.jsonl) · [验证](../evidence/187-intake/checks.txt) |
| [Exp188](../evidence/188-supplement/README.md) | 补充盲测提取 | 5 仓各得到 1 个新投影。 | [记录](../evidence/188-supplement/result/misses.jsonl) · [验证](../evidence/188-supplement/checks.txt) |
| [Exp189](../evidence/189-supplement-waveforms/README.md) | 补充双运行时 | 5 个片段独立重放，无失配。 | [记录](../evidence/189-supplement-waveforms/result/cases.jsonl) · [验证](../evidence/189-supplement-waveforms/checks.txt) |
| [Exp190](../evidence/190-supplement-routes/README.md) | 补充本地预测 | 再次交换两个选项的顺序。 | [记录](../evidence/190-supplement-routes/frozen/decisions.jsonl.gz) · [验证](../evidence/190-supplement-routes/checks.txt) |
| [Exp191](../evidence/191-supplement-replay/README.md) | 补充盲测核价 | 4 个可解片段均只需一次补测。 | [记录](../evidence/191-supplement-replay/result/outcomes.jsonl) · [验证](../evidence/191-supplement-replay/checks.txt) |
| [Exp192](../evidence/192-graphs/README.md) | 按故障混淆关系选择测试 | 重放 47 个漏判，保留可变延迟下的次优方案。 | [记录](../evidence/192-graphs/result/failures.jsonl.gz) · [验证](../evidence/192-graphs/checks.txt) |
| [Exp192b](../evidence/192b-local/README.md) | 本地模型留出预测 | 先保存 152 个不同提示的原始打分，再求留出标签。 | [记录](../evidence/192b-local/frozen/decisions.jsonl.gz) · [验证](../evidence/192b-local/checks.txt) |
| [Exp193](../evidence/193-settings/README.md) | 相位和许可留出 | 同一工程的 72 个配置中有 40 个可解，33 个有严格反馈收益。 | [记录](../evidence/193-settings/result/scores.jsonl.gz) · [验证](../evidence/193-settings/checks.txt) |
| [Exp194](../evidence/194-local-score/README.md) | 本地模型与固定策略 | 记录选项交换、拒判和相对固定策略的价格。 | [记录](../evidence/194-local-score/result/decisions.jsonl) · [验证](../evidence/194-local-score/checks.txt) |
| [Exp195](../evidence/195-timing/README.md) | 实测耗时 | 交错五轮共 1,440 次规划。 | [记录](../evidence/195-timing/result/medians.jsonl) · [验证](../evidence/195-timing/checks.txt) |
| [Exp196](../evidence/196-bindings/README.md) | 补工程声明 | 三个已知失败仓补充 5 个对象，按工程范围、类型和时间分别消融。 | [记录](../evidence/196-bindings/source/ablation.jsonl) · [验证](../evidence/196-bindings/checks.txt) |
| [Exp197](../evidence/197-linked-waveforms/README.md) | 补依赖后的双运行时 | 20,646 条路径一致，保留 1 个静默片段。 | [记录](../evidence/197-linked-waveforms/result/inactive.jsonl) · [验证](../evidence/197-linked-waveforms/checks.txt) |
| [Exp198](../evidence/198-clears/README.md) | 同拍清零机制 | 状态引导比同次数随机对照更常激活定时器。保留清零消融。 | [记录](../evidence/198-clears/result/witnesses.jsonl.gz) · [验证](../evidence/198-clears/checks.txt) |
| [Exp199](../evidence/199-reveal/README.md) | 额外相位观测 | 固定未知延迟的 32 个可解留出配置中，提前提供相位后有 8 个仍受益。 | [记录](../evidence/199-reveal/result/revealed.jsonl) · [验证](../evidence/199-reveal/checks.txt) |
| [Exp200](../evidence/200-joint/README.md) | 联合报告集合 | 复查两两混淆造成的保守估价并修正一个旧例。 | [记录](../evidence/200-joint/result/witnesses.jsonl.gz) · [验证](../evidence/200-joint/checks.txt) |
| [Exp201](../evidence/201-scancheck/README.md) | 离线入口验收 | 逐条核验已选方案、完整固定和完整反馈策略。 | [记录](../evidence/201-scancheck/result/trials.jsonl.gz) · [验证](../evidence/201-scancheck/checks.txt) |
