# Exp202–238 实验索引

[回到团队摘要](exp202-238.zh-CN.md) · [计价和复核命令](exp202-238-methods.zh-CN.md)

每行列出该轮实际生成的摘要。相邻目录内有完整数据、拒绝记录、摘要哈希和单测输出。压缩的 JSONL 可用 `gzip -dc` 逐行读取。Exp218 的计划先在 `a8c89fa` 提交，随后 `475b28b` 加入下载校验，最终复核再次检查两步。Exp208 至 Exp232 期间新增测试与旧测试同名，在 `4cda423` 恢复两个旧断言用例并保留新测试。

| 实验 | 分组 | 检验内容 | 数据 | 本地验证 |
|---|---|---|---|---|
| 202 | 开发回归 | 固定旧仓基线，记录拒绝原因和研究假设 | [result](../evidence/202-baseline/result/summary.json) | [日志](../evidence/202-baseline/checks.txt) |
| 203 | 开发回归 | 按原提交补齐清单、任务和声明文件 | [plan](../evidence/203-manifests/plan/summary.json) · [result](../evidence/203-manifests/result/summary.json) | [日志](../evidence/203-manifests/checks.txt) |
| 204 | 开发回归 | 检查工程范围、类型、时间参数和入口 | [result](../evidence/204-scope/result/summary.json) | [日志](../evidence/204-scope/checks.txt) |
| 205 | 开发回归 | 链接全局存储，隔离外部写入和无主读数 | [source](../evidence/205-shared/source/summary.json) · [result](../evidence/205-shared/result/summary.json) | [日志](../evidence/205-shared/checks.txt) |
| 206 | 开发回归 | 固定文件集后依次去掉类型、全局和计时绑定 | [result](../evidence/206-removal/result/summary.json) | [日志](../evidence/206-removal/checks.txt) |
| 207 | 开发回归 | 对历史投影独立编译并核对时钟与复位轨迹 | [capture](../evidence/207-runtime/capture/summary.json) · [result](../evidence/207-runtime/result/summary.json) | [日志](../evidence/207-runtime/checks.txt) |
| 208 | 开发回归 | 按周期和优先级生成释放序列，变换相位及顺序 | [source](../evidence/208-calendar/source/summary.json) · [capture](../evidence/208-calendar/capture/summary.json) · [result](../evidence/208-calendar/result/summary.json) | [日志](../evidence/208-calendar/checks.txt) |
| 209 | 开发回归 | 恢复独立引脚写入，搜索高低时长误绑定 | [source](../evidence/209-pins/source/summary.json) · [capture](../evidence/209-pins/capture/summary.json) · [result](../evidence/209-pins/result/summary.json) | [日志](../evidence/209-pins/checks.txt) |
| 210 | 开发回归 | 控制参数差异、激活时间和扫描量化 | [capture](../evidence/210-paired/capture/summary.json) · [result](../evidence/210-paired/result/summary.json) | [日志](../evidence/210-paired/checks.txt) |
| 211 | 开发回归 | 冻结两套本地模型的三向选择和选项轮换预测 | [plan](../evidence/211-forecast/plan/summary.json) · [result](../evidence/211-forecast/result/summary.json) | [日志](../evidence/211-forecast/checks.txt) |
| 212 | 开发回归 | 枚举固定、反馈、先测延迟三类方案，计入搜索工作 | [result](../evidence/212-choice/result/summary.json) | [日志](../evidence/212-choice/checks.txt) |
| 213 | 开发回归 | 扫描费率和延迟误报，保存持久化后平局变化的回归 | [result](../evidence/213-reliability/result/summary.json) | [日志](../evidence/213-reliability/checks.txt) |
| 214 | 开发回归 | 用代价下界跳过无收益搜索并复核 | [result](../evidence/214-prune/result/summary.json) | [日志](../evidence/214-prune/checks.txt) |
| 215 | 开发回归 | 比较记录末值、拍内脉冲和稳定时钟信息 | [bank](../evidence/215-transfer/bank/summary.json) · [result](../evidence/215-transfer/result/summary.json) | [日志](../evidence/215-transfer/checks.txt) |
| 216 | 开发回归 | 筛查多次调用遮蔽，逐个去掉可疑清除 | [plan](../evidence/216-screen/plan/summary.json) · [capture](../evidence/216-screen/capture/summary.json) · [result](../evidence/216-screen/result/summary.json) | [日志](../evidence/216-screen/checks.txt) |
| 217 | 冻结 | 冻结工程筛选、投影和计价策略 | [result](../evidence/217-freeze/result/summary.json) | [日志](../evidence/217-freeze/checks.txt) |
| 218 | 跨仓盲测 | 先锁定第九批工程再按对象标识取回源码 | [plan](../evidence/218-holdout/plan/summary.json) · [result](../evidence/218-holdout/result/summary.json) | [日志](../evidence/218-holdout/checks.txt) |
| 219 | 跨仓盲测 | 按预设口径执行新仓提取和匿名模型隔离 | [source](../evidence/219-unseen/source/summary.json) · [result](../evidence/219-unseen/result/summary.json) | [日志](../evidence/219-unseen/checks.txt) |
| 220 | 跨仓盲测 | 独立编译并重放新仓轨迹 | [capture](../evidence/220-native/capture/summary.json) · [result](../evidence/220-native/result/summary.json) | [日志](../evidence/220-native/checks.txt) |
| 221 | 跨仓盲测 | 逐份核验任务清单及可执行入口 | [source](../evidence/221-calendar/source/summary.json) · [capture](../evidence/221-calendar/capture/summary.json) · [result](../evidence/221-calendar/result/summary.json) | [日志](../evidence/221-calendar/checks.txt) |
| 222 | 跨仓盲测 | 筛查持久引脚和成对参数异常 | [source](../evidence/222-pin-audit/source/summary.json) · [capture](../evidence/222-pin-audit/capture/summary.json) · [result](../evidence/222-pin-audit/result/summary.json) | [日志](../evidence/222-pin-audit/checks.txt) |
| 223 | 跨仓盲测 | 搜索拍内脉冲与每拍复位 | [plan](../evidence/223-defects/plan/summary.json) · [capture](../evidence/223-defects/capture/summary.json) · [result](../evidence/223-defects/result/summary.json) | [日志](../evidence/223-defects/checks.txt) |
| 224 | 跨仓盲测 | 比较新仓可执行路径和不可辨识证据 | [bank](../evidence/224-strategies/bank/summary.json) · [result](../evidence/224-strategies/result/summary.json) | [日志](../evidence/224-strategies/checks.txt) |
| 225 | 历史计时 | 测量完整求解与下界剪枝的端到端时间 | [result](../evidence/225-timing/result/summary.json) | [日志](../evidence/225-timing/checks.txt) |
| 226 | 历史计时 | 分离相同响应复用与相位子表复用 | [result](../evidence/226-reuse/result/summary.json) | [日志](../evidence/226-reuse/checks.txt) |
| 227 | 已知修复 | 用上游真实修复前后版本核验方法局部变量检测 | [result](../evidence/227-methods/result/summary.json) | [日志](../evidence/227-methods/checks.txt) |
| 228 | 已知修复 | 改变空闲间隔，复核提前到期机制 | [capture](../evidence/228-lifetime/capture/summary.json) · [result](../evidence/228-lifetime/result/summary.json) | [日志](../evidence/228-lifetime/checks.txt) |
| 229 | 事后回归 | 恢复 HMI 写入事件并检查方法副作用 | [result](../evidence/229-external/result/summary.json) | [日志](../evidence/229-external/checks.txt) |
| 230 | 事后回归 | 交叉变换预热长度、写入时点与观测方式 | [capture](../evidence/230-events/capture/summary.json) · [result](../evidence/230-events/result/summary.json) · [cost](../evidence/230-events/cost/summary.json) | [日志](../evidence/230-events/checks.txt) |
| 231 | 事后回归 | 自动选择 CASE 判断条件与最少采样拍数 | [capture](../evidence/231-probes/capture/summary.json) · [result](../evidence/231-probes/result/summary.json) | [日志](../evidence/231-probes/checks.txt) |
| 232 | 事后回归 | 受限引用参数、紧凑地址及直接程序调用消融 | [source](../evidence/232-entries/source/summary.json) · [capture](../evidence/232-entries/capture/summary.json) · [result](../evidence/232-entries/result/summary.json) | [日志](../evidence/232-entries/checks.txt) |
| 233 | 事后回归 | 将健康状态加入复位故障假设 | [result](../evidence/233-healthy/result/summary.json) | [日志](../evidence/233-healthy/checks.txt) |
| 234 | 事后回归 | 改变复位滞后与测量费，定位反馈收益来源 | [capture](../evidence/234-delayed/capture/summary.json) · [result](../evidence/234-delayed/result/summary.json) · [cost](../evidence/234-delayed/cost/summary.json) | [日志](../evidence/234-delayed/checks.txt) |
| 235 | 事后回归 | 按工程任务周期和方法实现隔离调度影响 | [plan](../evidence/235-cadence/plan/summary.json) · [capture](../evidence/235-cadence/capture/summary.json) · [result](../evidence/235-cadence/result/summary.json) · [cost](../evidence/235-cadence/cost/summary.json) | [日志](../evidence/235-cadence/checks.txt) |
| 236 | 事后回归 | 扫描事件保持时长，区分采样前漏失和记录后误码 | [result](../evidence/236-logger/result/summary.json) | [日志](../evidence/236-logger/checks.txt) |
| 237 | 复核 | 验证离线工具和费率临界点 | [result](../evidence/237-tool/result/summary.json) | [日志](../evidence/237-tool/checks.txt) |
| 238 | 复核 | 复核历史重合、仓库分母和观测响应重复 | [result](../evidence/238-review/result/summary.json) | [日志](../evidence/238-review/checks.txt) |
