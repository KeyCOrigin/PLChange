# PLChange

[English](README.md) · 简体中文

[Exp61–82 团队报告](evidence/81-review/README.md) · [33 张工单的离线回放](evidence/73-review/replay.html) · [工作台](docs/workbench.zh-CN.md) · [全量验证](evidence/81-review/verification.log)

先测旧程序，再改两次，已见题回归通过 10/10，同仓新工单首测通过 4/9。在另外 9 个曾筛过的仓库上，冻结后首次测试 14 张新工单，通过 6/14。只向策略提供旧表达式变量后降到 4/14。各轮只验收局部行为。运行 `python3 -B -m scripts.verify_tickets` 可离线复核全部阶段。

[Exp50–60 实验报告](evidence/60-review/README.md) · [13 题逐步回放](evidence/60-review/replay.html) · [7 条完整编辑轨迹](evidence/60-review/examples.zip)

首次在 5 个留出仓库的 13 个 TwinCAT 历史变更上测试。固定模型首步，本地返工通过 9 题，模型返工通过 5 题，纯规则也通过 9 题。调整反例顺序后的 13/13 属于同题回归，第二次跨仓盲测只筛出 2 道布尔题。运行 `python3 -B -m scripts.verify_history` 可离线复核到 Exp60。

[Exp38–49 实验报告](evidence/49-review/README.md) · [离线交互回放](evidence/49-review/replay.html) · [17 个失败与修复案例](evidence/49-review/cases.zip)

新一轮五仓 XML 首测中，规则通过 9/9。另在 18 道自拟时序变更单上，DeepSeek low 情景首步通过 16/18，规则 13/18，接入相同搜索器后四步都能通过 18/18。格式、术语和接管实验单列为回归。运行 `python3 -B -m scripts.verify_research` 可复核到 Exp49。

[Exp30–37 实验报告](evidence/37-review/README.md) · [五步复现](docs/workbench.zh-CN.md) · [返工成功与失败的 XML 案例](evidence/37-review/rework.zip) · [开发计划](docs/roadmap.zh-CN.md)

新增 168 个 PLCopen 局部编辑任务。在另行冻结的跨仓首测中，Qwen 和 DeepSeek 分别通过 4/6，规则组通过 6/6。运行 `python3 -B -m scripts.verify_workbench` 可离线复核，包含旧版评测和新实验，无需密钥或模型权重。

[此前的整工程跨仓实验](evidence/29-review/README.md)先冻结策略，再对三个新仓库做首次评测。首测 6/10，改进后同题回归 10/10。包括[失败工程](evidence/27-results/blind-failures.zip)、[通过的工程](evidence/27-results/regression.zip)和[压力测试复核方法](docs/research-transfer.zh-CN.md)。

新增[三个真实 OpenPLC 工程的离线编辑实验](evidence/18-delivery/README.md)。本地 Qwen 在副本中修改梯形图、接收反例并返工。运行 `python3 -B -S -m scripts.export_openplc` 可复核工程、失败记录和独立编译输出。[复现指南](docs/openplc-edit.zh-CN.md)

此前实验让模型逐拍选择测试分支和输入，通过仿真反馈修改切换时的内部状态映射。见[反例与多轮修复实跑](evidence/10-agent/README.md)、[19 次失败尝试](evidence/10-agent/failures.json)和[复现说明](docs/agent-loop.zh-CN.md)。快速复核可运行 `python3 -B -m scripts.check_iterations`。

本分支新增了离线 Agent 评测工具。见[课题 8.1 方案](docs/track81-plan.zh-CN.md)、[复现步骤](docs/track81-replay.zh-CN.md)和[本地验证报告](evidence/README.md)。在仓库根目录运行 `python3 -B -m scripts.verify_local` 可无模型复核。下文的零样本实验和 Agent 实验分开统计。

PLChange 研究梯形图程序在线更新后，原有运行状态会不会引起输出变化。仓库提供**完整的 [PLChange-Bench v1.0 数据包](PLChange-Exp5D.zip)** 和 Qwen3-VL-8B-Instruct 本地零样本评测脚本。压缩包包含输入、答案、反例、来源索引、重建代码及前期实验归档。模型权重和本轮模型预测均不在仓库中。

## 评测范围

| 任务 | 条数 | 输入形式 | 评测内容 |
|---|---:|---|---|
| T1 | 104 | 新旧梯形图对照图 | 冷启动等价性，开发集 24，测试集 80 |
| T2 | 104 | 新旧梯形图对照图 | 在线更新风险，开发集 24，测试集 80 |
| T3 | 4 | 精简 LD 图结构及输入序列 | 两对程序各两种顺序，逐拍比较输出差异 |
| history | 25 | 历史版本 LD 图结构 | 五类历史变更证据，探索性分类 |
| micro | 6,483 | 功能块参数、迁移策略和输入历史 | 判断未来 Q 是否可能分歧，按功能块报告 |

全量运行调用模型 6,720 次。不同任务复用了部分程序，其中 T1 和 T2 共享 52 对等价程序。分别报告各项成绩，以 T2/test 为主，不计算混合总分。T3 和 history 是探索性评测，使用从 XML 提取的精简程序图，不能覆盖厂商工程的所有信息。标签不能证明现场发生过故障。

## 环境配置

推荐 Linux、Python 3.11 和 NVIDIA GPU。以下安装命令适用于兼容 CUDA 12.4 的驱动。已有适配的 PyTorch 可跳过 torch 安装。Ubuntu 缺少 DejaVu Sans 时执行 `sudo apt-get install fonts-dejavu-core`。

```bash
git clone https://github.com/KeyCOrigin/PLChange.git
cd PLChange
conda create -n plchange python=3.11 -y
conda activate plchange
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r exp6a/requirements.txt
python full/selftest.py
```

## 一键全量运行

在仓库根目录执行。MODEL 指向完整的本地 Hugging Face 权重目录，需包含 tokenizer、processor、chat template 和权重。模型离线加载。T3 和 history 首次运行需要联网访问 raw.githubusercontent.com，根据固定提交下载 25 对历史版本对应的 XML，校验 Git blob ID 并缓存。其余三个任务可离线运行。无需手动解压。

```bash
export MODEL=/你的本地路径/Qwen3-VL-8B-Instruct
export CUDA_VISIBLE_DEVICES=0
bash full/run.sh
```

也可分批运行，每批使用独立输出目录。相对路径以 full/ 为基准。历史程序图文本较长，显存需求可能高于图片任务。脚本不自动截断。

```bash
OUT=results_main bash full/run.sh T1 T2
OUT=results_blocks bash full/run.sh micro
OUT=results_cases bash full/run.sh T3 history
```

仅自检输入时执行 `python full/prepare_all.py` 和 `python full/evaluate.py --check --model .`。脚本逐条保存预测，中断后使用原命令和相同配置续跑。重新评分可执行 `python full/score_all.py --out full/results`。若只想复现旧版 Exp6-A 的 80 道 T2 测试题，设置好 MODEL 后执行以下命令。

```bash
cd exp6a
python prepare.py
python run.py --model "$MODEL"
python score.py
```

## 评测协议与结果

每题独立对话，batch size 为 1，贪心解码，优先 BF16，否则 FP16，使用 SDPA。字母回答最多生成 8 个 token，T3 的 JSON 最多 512 个。提示不含标准答案、文件名和分组。T1/T2 只输入图片和固定提示。T2 复用[原版提示词](exp6a/prompt.txt)，其余任务见 [tasks.py](full/tasks.py)。

- `full/results/predictions.jsonl` 逐题保存原始回答、ID、token 数和生成耗时，不计预处理。
- `metrics.json` 分任务、数据划分、T2 来源和功能块报告。T2 总准确率覆盖所有类别。风险精确率、召回率和 F1 排除真实拒绝项。T2 测试集含 9 个风险、66 个保持、5 个拒绝。无效回答按错题处理，无定义比率记为 null。T3 按整条 JSON 轨迹精确匹配，忽略对象键顺序。
- `errors.jsonl` 汇总错题。`config.json` 包含本地模型路径和哈希，分享前请检查。

标准答案公开，推理时请勿提供给模型。T2 的 5 个延迟风险来自同一合成模板家族。归档里的单周期基线不代表 Qwen 成绩，需本地推理后才能获得模型结果。

## 数据来源

公开梯形图派生自 Pierre Dantas、Lucas C. Cordeiro 和 Waldir Junior 的 [ESBMC-PLC benchmark suite v1.0.0](https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0)，使用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。改动包括变量重命名、布尔规范化、重构、极性翻转、去重和绘图。原始声明保留在压缩包中。历史项目保留各自权利。仓库根目录 MIT 许可证适用于项目代码。
