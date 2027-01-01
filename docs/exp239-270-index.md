# Exp239–270 证据索引

[团队结论](exp239-270.zh-CN.md) · [试验方法与复现](exp239-270-methods.zh-CN.md) · [真实修复配对数据集](../evidence/242-repairs/README.md)

仅 Exp248–251 属于本次新仓首测。Exp252 之后的新仓结果均属事后分析。第 242 轮建立的修复数据独立统计。每轮的检查记录包括当时执行的单元测试与归档重算。部分测试文件在实验过程中加入，当前代码的全部检查以干净快照重放为准。

| 编号 | 研究内容 | 归档 | 验证 |
|---|---|---|---|
| [Exp239](../plcbench/audit/exp239.py) | 回算旧投影及三拍先验，预注册三条线 | [result](../evidence/239-baseline/result/summary.json) | [复核](../evidence/239-baseline/checks.txt) |
| [Exp240](../plcbench/audit/exp240.py) | 固定公开 Git 历史，筛选候选变更 | [result](../evidence/240-history/result/summary.json) | [复核](../evidence/240-history/checks.txt) |
| [Exp241](../plcbench/audit/exp241.py) | 锁定单版本规则、标签与输入窗口 | [result](../evidence/241-rules/result/summary.json) | [复核](../evidence/241-rules/checks.txt) |
| [Exp242](../plcbench/audit/exp242.py) | 建立真实修复版本对，记录筛除原因 | [result](../evidence/242-repairs/result/summary.json) | [复核](../evidence/242-repairs/checks.txt) |
| [Exp243](../plcbench/audit/exp243.py) | 本机单版本分类与整文件扫描 | [result](../evidence/243-screens/result/summary.json) | [复核](../evidence/243-screens/checks.txt) |
| [Exp244](../plcbench/audit/exp244.py) | 旧工程等文件回归及四项消融 | [source](../evidence/244-expanded/source/summary.json) · [result](../evidence/244-expanded/result/summary.json) | [复核](../evidence/244-expanded/checks.txt) |
| [Exp245](../plcbench/audit/exp245.py) | 旧工程跨运行时轨迹复核 | [capture](../evidence/245-timing/capture/summary.json) · [result](../evidence/245-timing/result/summary.json) | [复核](../evidence/245-timing/checks.txt) |
| [Exp246](../plcbench/audit/exp246.py) | 一拍与三拍预演，建立重叠反例 | [result](../evidence/246-rehearsal/result/summary.json) | [复核](../evidence/246-rehearsal/checks.txt) |
| [Exp247](../plcbench/audit/exp247.py) | 冻结算法、计价、获取与评测流程 | [result](../evidence/247-freeze/result/summary.json) | [复核](../evidence/247-freeze/checks.txt) |
| [Exp248](../plcbench/audit/exp248.py) | 固定新仓树和对象，登记未入选原因 | [plan](../evidence/248-transfer/plan/summary.json) | [复核](../evidence/248-transfer/checks.txt) |
| [Exp249](../plcbench/audit/exp249.py) | 按冻结规则提取并排除匿名重复 | [source](../evidence/249-unseen/source/summary.json) · [result](../evidence/249-unseen/result/summary.json) | [复核](../evidence/249-unseen/checks.txt) |
| [Exp250](../plcbench/audit/exp250.py) | 新仓正常和复位执行轨迹核对 | [capture](../evidence/250-runtime/capture/summary.json) · [result](../evidence/250-runtime/result/summary.json) | [复核](../evidence/250-runtime/checks.txt) |
| [Exp251](../plcbench/audit/exp251.py) | 冻结后的首次跨仓成绩 | [result](../evidence/251-blind/result/summary.json) | [复核](../evidence/251-blind/checks.txt) |
| [Exp252](../plcbench/audit/exp252.py) | 标签方向、代码长度和所有者集中度 | [result](../evidence/252-bias/result/summary.json) | [复核](../evidence/252-bias/checks.txt) |
| [Exp253](../plcbench/audit/exp253.py) | 版本顺序交换与标识符遮蔽 | [plan](../evidence/253-choice/plan/summary.json) · [result](../evidence/253-choice/result/summary.json) | [复核](../evidence/253-choice/checks.txt) |
| [Exp254](../plcbench/audit/exp254.py) | 已知修复要求的有限输入复现 | [result](../evidence/254-contracts/result/summary.json) | [复核](../evidence/254-contracts/checks.txt) |
| [Exp255](../plcbench/audit/exp255.py) | 相位、采样丢失、读出错位与保留长度 | [result](../evidence/255-reliability/result/summary.json) | [复核](../evidence/255-reliability/checks.txt) |
| [Exp256](../plcbench/audit/exp256.py) | 允许在补测过程中选择读相位的时机 | [result](../evidence/256-interleave/result/summary.json) | [复核](../evidence/256-interleave/checks.txt) |
| [Exp257](../plcbench/audit/exp257.py) | 单控制器 17 个延迟的重放 | [capture](../evidence/257-phase/capture/summary.json) · [result](../evidence/257-phase/result/summary.json) | [复核](../evidence/257-phase/checks.txt) |
| [Exp258](../plcbench/audit/exp258.py) | 相位报价临界点与主动反馈收益 | [result](../evidence/258-frontier/result/summary.json) | [复核](../evidence/258-frontier/checks.txt) |
| [Exp259](../plcbench/audit/exp259.py) | 每次补测独立改变相位 | [result](../evidence/259-drift/result/summary.json) | [复核](../evidence/259-drift/checks.txt) |
| [Exp260](../plcbench/audit/exp260.py) | 主程序调用、周期和输入来源恢复 | [result](../evidence/260-callers/result/summary.json) | [复核](../evidence/260-callers/checks.txt) |
| [Exp261](../plcbench/audit/exp261.py) | 拆分调用周期和输入约束 | [result](../evidence/261-drives/result/summary.json) | [复核](../evidence/261-drives/checks.txt) |
| [Exp262](../plcbench/audit/exp262.py) | 接回主程序心跳后双运行时核验 | [capture](../evidence/262-runtime/capture/summary.json) · [result](../evidence/262-runtime/result/summary.json) | [复核](../evidence/262-runtime/checks.txt) |
| [Exp263](../plcbench/audit/exp263.py) | 独立推导心跳序列并检验可达性 | [result](../evidence/263-reachability/result/summary.json) | [复核](../evidence/263-reachability/checks.txt) |
| [Exp264](../plcbench/audit/exp264.py) | 直接观测计时器已用时间 | [capture](../evidence/264-elapsed/capture/summary.json) · [result](../evidence/264-elapsed/result/summary.json) | [复核](../evidence/264-elapsed/checks.txt) |
| [Exp265](../plcbench/audit/exp265.py) | 额外计时阈值位置、成本与保留方式 | [result](../evidence/265-thresholds/result/summary.json) | [复核](../evidence/265-thresholds/checks.txt) |
| [Exp266](../plcbench/audit/exp266.py) | 读数误差带与阈值边界 | [result](../evidence/266-band/result/summary.json) | [复核](../evidence/266-band/checks.txt) |
| [Exp267](../plcbench/audit/exp267.py) | 重跑五种时钟序列 | [capture](../evidence/267-jitter/capture/summary.json) · [result](../evidence/267-jitter/result/summary.json) | [复核](../evidence/267-jitter/checks.txt) |
| [Exp268](../plcbench/audit/exp268.py) | 同一策略覆盖五种时钟 | [result](../evidence/268-robust/result/summary.json) | [复核](../evidence/268-robust/checks.txt) |
| [Exp269](../plcbench/audit/exp269.py) | 按所有者隔离的阈值校准 | [result](../evidence/269-calibration/result/summary.json) | [复核](../evidence/269-calibration/checks.txt) |
| [Exp270](../plcbench/audit/exp270.py) | 盲测原分、响应去重和规划成本统一复核 | [result](../evidence/270-review/result/summary.json) | [复核](../evidence/270-review/checks.txt) |

## 复核记录

[旧版完整验证](../evidence/270-review/checks/previous.txt) · [本轮完整验证](../evidence/270-review/checks/full.txt) · [无缓存验证](../evidence/270-review/checks/archive-only.txt) · [两次本地推理对比](../evidence/270-review/repeat/comparison.json) · [原始数据校验值](../evidence/270-review/raw.sha256) · [结果复查脚本](../scripts/recheck_239_270.sh)
