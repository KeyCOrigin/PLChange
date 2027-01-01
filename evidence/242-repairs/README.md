# TwinCAT 历史修复配对集

从[版本对清单](result/pairs.jsonl)读取 46 次上游修复。每一行对应一个提交、一个父提交和同一路径的两个 Git 对象。共有 14 个仓库、8 个所有者、38 个不同的仓库与路径组合、91 个不同文件对象。编号 86 与 87 共享一个版本。若划分训练与测试，至少按所有者或共享对象分组。32 次修复来自 pcdshub，汇总比例易受这组影响。

## 数据来源与标签

[仓库版本](../240-history/heads.jsonl)覆盖 52 个本地公开仓库镜像。先用提交标题、变更规模和文件范围从 952 条命中修复关键词的记录筛出 [100 个候选](../240-history/result/candidates.jsonl)。候选要求一个符合筛选条件的改动文件，其他文件仍可能随同提交。检查单父关系、修复前后路径与对象哈希。每个提交至多取一对。

固定规则和模型输入后，Codex 结合提交说明与 ST 变更筛选可辨认的行为修正，写入[逐条标注](review.tsv)。例如[计时器漏调用](https://github.com/BROTLib/BROTLib/commit/30ff91c541f4c91bca0086a4b715467ce2a10155)、[正常信号极性](https://github.com/pcdshub/lcls-twincat-common-components/commit/2a2264d294bc101eae09858d1fad74c795bacfac)和[移位参数顺序](https://github.com/tcunit/TcUnit/commit/034831b543f8af27afd941244c68113f1739e1cd)。未做第二人独立标注或整机复现。标签表达上游修复意图，有误标可能。修复前为目标阳性，修复后仅对该目标为阴性。不可据此判断整份文件无其他缺陷。

[排除的 54 对](result/excluded.jsonl)含 ST 正文归一化后相同 17、功能或混合变更 11、跨多个实现体 9、编译或语法 7、上下文超限 5、XML 异常 2、含义不确定 2 和结构变化 1。关键词、大小、语言和单实现体限制会漏掉大规模修复、声明变更及未被修复的真实缺陷。这是历史回归样本，不能用来估计现场故障率。

## 字段与复核

| 字段 | 含义 |
|---|---|
| `id` | 在 100 个候选中的零起始行号，保留原编号 |
| `repo`、`url`、`path` | 上游仓库、修复提交链接和文件路径 |
| `parent`、`commit` | 修复前后提交 ID |
| `before`、`after` | 文件的 Git 对象 ID，也是本地缓存文件名 |
| `category`、`target` | 缺陷类型与待核对的行为 |
| `section` | XML 中非空 ST 文本按遍历顺序从 0 起编号 |
| `versions` | 每侧的 SHA-256、变更行、可见范围及两种标签顺序的提示哈希。行号从 ST 正文第 1 行起算。纯插入时前版本的变更行可为空 |
| `plus`、`minus` | 该 XML 文件在 Git 的增删行数 |

默认只分发清单、评分、模型输出和重建脚本。源文件保留在本地缓存，由上游各仓库授权条款约束。从仓库根目录运行以下命令可取回候选，以对象 ID 校验并复核筛选和评分。下载需要网络。若原仓库或历史版本已不可访问，脚本会暴露缺件。

```sh
export PLC239="$PWD/.plchange-evidence/exp239-work"
export PLC239_PAIRS="$PLC239/pairs"
PYTHONPATH=. python3 -B -S scripts/objects_248.py --pairs
python3 -B -S -m plcbench.audit.exp242 --check evidence/242-repairs/result
python3 -B -S -m plcbench.audit.exp243 --check evidence/243-screens/result
```

已有本地 Git 镜像时，设 `PLC239_REPOS` 指向以 `owner--repo` 命名的镜像目录，运行 `PYTHONPATH=. python3 -B -S scripts/revisions_242.py`，同时核验父提交和路径。按下载清单直接取文件只能核对文件内容。

## 评分

完整文件规则扫描全部 ST 正文，任意告警即阳性。局部规则和模型只看同一实现体从首个差异到末个差异、两侧各加至多六行的非空片段。归一化会移除注释及部分字符串，可能抹去语义。模型不知道文件名、路径、提交说明、目标描述、另一侧代码或前后顺序。局部测试已经提供了大致位置。另有[双版本顺序压力测试](../253-choice/result/summary.json)，不得混入单版本指标。

准确率按 92 次判断计算。精确率为真阳性数除以全部阳性预测数，召回率为真阳性数除以 46。前后同时正确要求修复前报出、修复后消失。[误报和漏报](../243-screens/result/failures.jsonl)按规则与编号定位。[留一所有者校准](../269-calibration/result/folds.jsonl)每次只在其他所有者上选阈值，检查两侧文件和提示均无跨组重复。方法设计看过回归结果，仍属探索性复核。

在仓库根目录设置上述缓存变量后，运行 `PYTHONPATH=. python3 -B -S scripts/materialize_242.py`。本机索引位于 `$PLC239/repair-pairs/README.md`，每对包括原始的 `before.TcPOU`、`after.TcPOU` 与 `metadata.json`。
