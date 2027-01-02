# PLChange

[English](README.md) · 简体中文

[T2 Full218](T2/) 已替换两个评测入口中的旧 T2。[v1 归档](PLChange-Exp5D.zip) 保留历史快照，供 T1、T3、history 和 micro 使用。仓库不含模型权重。

## 评测范围

| 任务 | 条数 | 输入形式 | 评测内容 |
|---|---:|---|---|
| T1 | 104 | 新旧梯形图对照图 | 冷启动等价性，开发集 24，测试集 80 |
| T2 | 218 | 匿名梯级 JSON | Full218，109 安全、109 风险 |
| T3 | 4 | 精简 LD 图结构及输入序列 | 两对程序各两种顺序，逐拍比较输出差异 |
| history | 25 | 历史版本 LD 图结构 | 五类历史变更证据，探索性分类 |
| micro | 6,483 | 功能块参数、迁移策略和输入历史 | 判断未来 Q 是否可能分歧，按功能块报告 |

全量评测共 6,834 次请求。T2/test 为完整题池，含 76 个程序变体和 109 对题，不另划开发集。各任务分开报告。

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

设置 MODEL 后单独运行新版 T2。切换版本后请使用新输出目录。

```bash
OUT=results_full218 bash full/run.sh T2
```

## 评测协议与结果

T1 使用图片。T2 使用[任务说明](T2/prompt.txt)和 blind.jsonl 中的新旧程序，默认只生成选项字母。可选动作反例评分见 [T2 说明](T2/README.md)。

- `full/results/predictions.jsonl` 逐题保存原始回答、ID、token 数和生成耗时，不计预处理。
- metrics.json 报告 T2 准确率、整对准确率、风险精确率、召回率、F1 和各子类成绩。A 为 UNSAFE，B 为 SAFE，无效回答计错。
- `errors.jsonl` 汇总错题。`config.json` 包含本地模型路径和哈希，分享前请检查。

请勿将答案及配对信息输入模型。T2 共 22 个子方向，使用 PLC-Bench 改编程序和合成修改。[来源与许可](T2/README.md)。

## 数据来源

公开梯形图派生自 Pierre Dantas、Lucas C. Cordeiro 和 Waldir Junior 的 [ESBMC-PLC benchmark suite v1.0.0](https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0)，使用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。改动包括变量重命名、布尔规范化、重构、极性翻转、去重和绘图。原始声明保留在压缩包中。历史项目保留各自权利。仓库根目录 MIT 许可证适用于项目代码。
