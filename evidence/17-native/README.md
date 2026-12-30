# 独立编译交叉检查

17 组实验共保存 181 份[原件及候选快照索引](rounds.json)。按 main.ld 的 SHA-256 去重后共 35 份，成功、失败和未修改版本全部进入交叉检查。

1. 使用 [OpenPLC Editor 的 emitLdBody](https://github.com/Autonomy-Logic/openplc-editor/blob/e4781242bc839853f43cc5c170bda6210681c0b9/src/backend/shared/transpilers/st-transpiler/walker/ld.ts)直接转译每份梯形图的 JSON，保留[全部 ST 正文](bodies.json)。转译中出现警告或额外临时变量会终止检查。
2. 将每份 ST 正文装入[测试功能块](cases.st)。用 [MATIEC](https://github.com/beremiz/matiec/tree/dd35fae5004b5c678a8e31d0afe96fd504f7166b) 生成 C，再由本机 Clang 编译执行。工具版本与测试驱动摘要见[构建记录](build.json)。
3. 对每个版本枚举所有布尔状态和输入，包括可能不可达的组合。每个组合独立初始化，R_TRIG 的历史位写入 M。按状态变量、输入变量的顺序从低位到高位枚举。保存每一扫描结束后所有状态位，每位一字节。[原始结果](vectors.bin.gz)按 LD 摘要排序，[索引](summary.json)记录各段偏移、长度和摘要。Python 仿真逐字节复算，107,032 次单扫描均一致。

这验证的是转译后逻辑与本地解释器的一致性。错误方案也应得到一致的错误行为。是否满足变更单由独立的行为规则与可达状态遍历判定。原工程配置和设备映射仅做完整性检查。没有启动厂商编辑器界面、PLC Runtime 或物理 I/O。
