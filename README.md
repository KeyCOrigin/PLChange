# PLChange

## Exp6-A · Qwen3-VL-8B-Instruct 零样本梯形图评测

第一轮只跑 PLChange-Bench v1 的 T2 测试集。共 80 个有方向的在线变更任务，每题一张左右并排的旧版与新版梯形图。模型只看图片和固定英文提示，不给结构化代码、示例、标签或验证工具。单次贪心解码，batch size 为 1，不微调。

### 1. 环境

推荐 Linux、Python 3.11、支持 CUDA 12.4 的 NVIDIA 驱动和一张 24 GB 显卡。以下为建议配置，未在目标显卡上实测。已装兼容 PyTorch 的环境可跳过 torch 安装。渲染需要 DejaVu Sans，Ubuntu 缺少字体时运行 `sudo apt-get install fonts-dejavu-core`。

```bash
git clone https://github.com/KeyCOrigin/PLChange.git
cd PLChange/exp6a
conda create -n plchange python=3.11 -y
conda activate plchange
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r requirements.txt
python -c "import torch, transformers; print(torch.__version__, transformers.__version__, torch.cuda.is_available())"
```

### 2. 本地运行

将 MODEL 替换为本机完整的 Hugging Face 格式 **Qwen3-VL-8B-Instruct** 目录，包含模型权重、config、tokenizer、processor 和 chat template。这里没有使用 Thinking 或量化版本。推理脚本只读本地权重。

```bash
export MODEL=/your/local/Qwen3-VL-8B-Instruct
python prepare.py
CUDA_VISIBLE_DEVICES=0 python run.py --model "$MODEL"
python score.py
```

prepare.py 会在 images 下生成 80 张 PNG。run.py 自动优先使用 BF16，否则使用 FP16，使用 SDPA，每题最多生成 8 个 token。只接受去除首尾空白后的单个大写字母。中断后用原命令续跑，按 ID 跳过已写入的结果。模型、提示或配置变化时请用新的目录，例如在推理和评分命令后均追加 `--out results_v2`。

### 3. 结果

| 文件 | 用途 |
|---|---|
| results/predictions.jsonl | 每题 ID、原始回答、预测标签、生成耗时及 token 数 |
| results/metrics.json | 整体准确率、风险 Precision / Recall / F1、混淆计数、无效回答数、分来源指标 |
| results/errors.jsonl | 错题与对应真值 |
| results/config.json | 本地模型路径、软件版本、GPU、提示和图片哈希，分享前检查本地路径 |

生成耗时不含图片预处理和模型加载。脚本逐题落盘。评分要求 80 个 ID 齐全且不重复。无效回答按错题计入准确率，分母为零的指标用 null 表示。仓库不含模型权重和预测成绩。

### 4. 评测定义

左旧右新。触点斜线表示常闭，圆圈为线圈。输入每拍任意，初态全零，梯级从上到下立即写入。两个版本冷启动等价。运行旧版至少一拍后在线更新，与从初始时刻持续运行新版的参考程序比较，输入历史相同。只比较更新后各拍结束时的可观察输出。协议沿用 Exp4 的同名状态保留、新增清零、删除内部线圈拒绝规则。

| 答案 | 标签 | 含义 |
|---|---|---|
| A | risk | 存在导致输出分歧的输入历史和后续序列 |
| B | preserved | 所有历史和后续序列的输出一致 |
| C | rejected | 按指定规则拒绝更新 |

整体准确率基于 80 题。风险检测仅在真实接受更新的 75 题上计分，9 题 risk，66 题 preserved，另 5 题 rejected 只参与整体指标。优先报告风险召回、F1、误报、漏报和分来源表现。五个合成风险方向属于同一延迟模板家族，不能据此推断现场发生率。

### 数据来源

[测试输入](exp6a/data/test.jsonl)与[评分标签](exp6a/data/gold.jsonl)来自 PLChange-Bench v1 的 T2 test。prepare.py 只读取输入，run.py 仅读图片和[提示词](exp6a/prompt.txt)，score.py 单独读取标签。输入是已规范化的单支路布尔梯级，非厂商界面截图。渲染器仅覆盖本测试集语法，不支持任意 PLCopen 工程。

公开图来源为 Pierre Dantas、Lucas C. Cordeiro、Waldir Junior 的 [ESBMC-PLC benchmark suite v1.0.0](https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0)。改动包括变量重命名、布尔梯级提取、等价重构、双向更新、去重和重新绘图。测试数据及其衍生图按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。仓库根目录 MIT 许可证适用于本项目代码。
