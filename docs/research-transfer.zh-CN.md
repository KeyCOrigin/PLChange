# 跨仓实验复核指南

[逐题结果与压力测试](../evidence/29-review/README.md) · [冻结记录](../evidence/19-freeze/README.md) · [工程与输入边界](../evidence/20-intake/README.md)

## 复算已有证据

Python 3.12 在仓库根目录运行。前三条是按需复查，最后一条涵盖全部旧任务和本次实验。只用标准库，无需网络或模型。全量回放会重新写入大量临时副本，在本机需要约一两分钟。

```sh
python3 -B -S -m scripts.holdout
python3 -B -S -m scripts.pressure
python3 -B -S -m scripts.research_report
python3 -B -S -m scripts.verify_local
```

1. holdout 按冻结清单检查策略、原件和变更单，重建提示、决策和父版本。使用保存的模型分数，逐轮重新写盘，检查作用范围及所有状态转移。封存后重新运行同一策略也只算复现。
2. pressure 对每个任务的合法字段组合逐个写盘、重读、穷举状态对。固定首项的轨迹须与首测一致。基于已验证表再做顺序扰动，这张表没有接入 Agent。order_stress 和 interaction 则在新策略每个未见的决策前缀上实际重写、重读并验证，完全相同的前缀共享计算。
3. research_report 复算首测、回归、打分扰动、小网络训练、全域原生输出及两份打包工程。所有编辑记录的 LD 摘要都要出现在原生扫描表里。编号以记录文件所在目录为准。逐轮 JSON 的 base 指向实际父版本，.patch 均相对未编辑原件。可在原件副本的 project/ 中使用 git apply 应用。
4. verify_local 还会跑单元测试和历史回放。实测时间单独保存在每次首测的 timing.json 内，回放不声称能重现墙钟耗时。

## 新建一次本机运行

先按[本地模型说明](openplc-edit.zh-CN.md)准备 Python 环境，设置 MODEL_DIR 为冻结的 Qwen2.5-0.5B-Instruct 本机目录。每次使用新的目标目录，不覆盖盲测或失败文件。下列命令重做首测策略和最终两种干预。

```sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
.venv-plchange/bin/python -B -m scripts.holdout --run .plchange-evidence/repeated-first --model "$MODEL_DIR"
.venv-plchange/bin/python -B -m scripts.interaction --root .plchange-evidence/repeated-interaction --model "$MODEL_DIR"
```

使用 scripts.recheck 可复跑加长和取消补测，scripts.refit 可复跑预演与组合操作，增加 --balance 切换同分规则。均接受 --model 和 --root。scripts.ranker_study 用标准库重训小网络核对归档，不改 Qwen。其 --create 配合 --folder 可写到新目录。

## 再次独立编译

先按[工具链配置](openplc-edit.zh-CN.md)准备固定版本的 OpenPLC Editor、MATIEC 和 Clang。下面只在本地编译离线测试块。原工程的设备、串口和 Modbus 配置没有执行。

```sh
python3 -B -S -m scripts.native_transfer --build .plchange-evidence/repeated-native \
  --editor "$EDITOR_SRC" --matiec "$MATIEC_SRC" --iec2c .plchange-evidence/mat-build/bin/iec2c
```

核对[向量摘要](../evidence/26-native/summary.json)。单次扫描的一致性、变更单的可达状态验收、真实设备行为分开解释。最后一项未测试。若要从 Git 对象重建原件，按 sources.json 提供的仓库名保存三个本地克隆，使用 `python3 -B -S -m scripts.intake 克隆父目录 新输出目录`。

## 如何理解几种成本

一次写盘可以同时改几个字段。预演次数统计的是候选在已知反例和邻居上执行的短轨迹，不包括父版本排序时对旧版的重测，也不包括完整状态遍历。前向次数按候选分数调用统计，输入 token 包含每次重复的上下文。模型既没有统一读取所有候选的隐含测试结果，也没有在训练阶段看到新仓库的标签。最终策略需要比首测更多的局部反馈，故不能把全部提升都归于模型能力。
