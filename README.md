# PLChange

English · [简体中文](README.zh-CN.md)

[Experiments 61–82 · Chinese team report](evidence/81-review/README.md) · [Offline comparison of 33 issues](evidence/73-review/replay.html) · [Verification log](evidence/81-review/verification.log)

Testing the original program before two edits yielded 10/10 on familiar issues and 4/9 on new issues from the same repositories. The frozen policy matched 6/14 local targets in a separate first run on new issues from previously screened repositories. Hiding inputs introduced by the historical fix reduced this to 4/14. These checks cover individual expressions. Run `python3 -B -m scripts.verify_tickets` to verify all stages offline.

[Experiments 50–60](evidence/60-review/README.md) · [Offline replay](evidence/60-review/replay.html) · [Seven edit histories](evidence/60-review/examples.zip)

On 13 historical TwinCAT changes from five held-out repositories, local repair after the same model opening solved 9 cases. Model-led repair solved 5. A deterministic baseline also solved 9. An improved test order reached 13/13 on the same cases in regression. A second holdout yielded only two Boolean tasks. Run `python3 -B -m scripts.verify_history` offline to verify through Exp60.

[Experiments 38–49](evidence/49-review/README.md) · [Offline comparison and replay](evidence/49-review/replay.html) · [17 failure and recovery cases](evidence/49-review/cases.zip)

A deterministic policy solved all nine scoped XML tasks from five new repositories. In a separate evaluation of 18 authored monitoring requests, DeepSeek low solved 16 on the first attempt and a language rule solved 13. With the same planner, both solved all 18 in four decisions. Format, vocabulary and handoff regressions are reported separately. Run `python3 -B -m scripts.verify_research` for offline reproduction.

[PLCopen workbench and experiments 30–37](evidence/37-review/README.md) · [Reproduction guide](docs/workbench.zh-CN.md) · [Successful and failed XML edits](evidence/37-review/rework.zip)

The development set contains 168 scoped Boolean editing tasks. In a separate six-task cross-repository evaluation, Qwen and DeepSeek each passed four tasks. A deterministic policy passed all six. Run `python3 -B -m scripts.verify_workbench` for offline replay without model weights or API credentials.

[Frozen cross-repository evaluation](evidence/29-review/README.md) covers five projects in three new repositories. The first run passed 6/10 tasks. After changes to editing and search, regression passed 10/10 on those same tasks. [Reproduction guide](docs/research-transfer.zh-CN.md)

[OpenPLC editing experiments](evidence/18-delivery/README.md) include three project packages, failed edits and native scan traces. Run `python3 -B -S -m scripts.export_openplc` for offline verification. [Reproduction guide in Chinese](docs/openplc-edit.zh-CN.md)

The [interactive experiments](evidence/10-agent/README.md) include stepwise witness generation, counterexample-guided state migration repairs and negative cases. Run `python3 -B -m scripts.check_iterations` for offline replay and independent checks. Mappings are for the simulator only.

This branch adds an offline agent workspace for Boolean LD updates. Run `python3 -B -m scripts.verify_local` from this directory to check the archived trajectories and reports without model weights. See the [replay guide](docs/track81-replay.zh-CN.md) and [development results](evidence/README.md) in Chinese. The agent experiments are separate from the zero-shot evaluation below.

Evaluate whether a PLC ladder logic change can alter observable behavior after an online update. This repository includes the **complete [PLChange-Bench v1.0 archive](PLChange-Exp5D.zip)** and a local zero-shot evaluation runner for Qwen3-VL-8B-Instruct. The archive contains inputs, gold labels, witnesses, source references, rebuild scripts and previous experiment artifacts. It does not include model weights or new model predictions.

## Coverage

| Track | Records | Model input | Report |
|---|---:|---|---|
| T1 | 104 | Paired ladder image | Cold-start equivalence, 24 dev and 80 test |
| T2 | 104 | Paired ladder image | Online update risk, 24 dev and 80 test |
| T3 | 4 | Compact LD graphs and input traces | Exact scan-by-scan differences, two pairs in two orders |
| history | 25 | Historical LD graphs | Exploratory five-way evidence classification |
| micro | 6,483 | Block parameters, migration policy and input history | Future Q divergence by block type |

The full run makes 6,720 independent requests. These records overlap and are not independent programs. T1 and T2 share 52 equivalent pairs. Evaluate each track separately. Use T2/test as the primary result. T3 and history are exploratory adaptations. Their graphs are compact projections of XML, not full vendor projects. No field incident is established by these labels.

## Environment

Linux, Python 3.11, NVIDIA GPU. Example for a CUDA 12.4 compatible driver. Skip the torch installation if an appropriate PyTorch environment is already available. Install DejaVu Sans if needed (`sudo apt-get install fonts-dejavu-core` on Ubuntu).

```bash
git clone https://github.com/KeyCOrigin/PLChange.git
cd PLChange
conda create -n plchange python=3.11 -y
conda activate plchange
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
python -m pip install -r exp6a/requirements.txt
python full/selftest.py
```

## Full run

Run from the repository root. Set MODEL to a local, complete Hugging Face checkpoint including tokenizer, processor, chat template and weights. The runner loads weights offline. On the first run T3 and history require network access to raw.githubusercontent.com for the 25 historical pairs. Their XML is fetched by pinned commit, verified against Git blob IDs and cached locally. The other three tracks work offline. No manual extraction is necessary.

```bash
export MODEL=/your/local/Qwen3-VL-8B-Instruct
export CUDA_VISIBLE_DEVICES=0
bash full/run.sh
```

To run selected tracks separately, use a different output directory per invocation. Relative output paths are resolved under full/. The long graph prompts may require more GPU memory than the image tasks. No silent truncation is applied.

```bash
OUT=results_main bash full/run.sh T1 T2
OUT=results_blocks bash full/run.sh micro
OUT=results_cases bash full/run.sh T3 history
```

To check inputs without inference, run `python full/prepare_all.py` and `python full/evaluate.py --check --model .`. To resume, repeat the original command with the same settings. Each answer is flushed to disk. Re-score with `python full/score_all.py --out full/results`. To reproduce the original 80-image T2 test only, run the following in exp6a/ with MODEL set.

```bash
cd exp6a
python prepare.py
python run.py --model "$MODEL"
python score.py
```

## Protocol and outputs

The runner uses batch size 1, greedy decoding, BF16 if supported or FP16, SDPA and 8 generated tokens for letter answers or 512 for T3 JSON. Each record starts a fresh conversation. Inputs omit gold labels, filenames and groups from the prompt. T1/T2 use only the rendered image and fixed instructions. T2 follows [the original prompt](exp6a/prompt.txt). Other prompts are in [tasks.py](full/tasks.py).

- `full/results/predictions.jsonl` contains raw answers, IDs, token counts and generation seconds, excluding preprocessing.
- `metrics.json` separates tracks, splits, T2 origins and block types. T2 accuracy includes all labels. Risk precision, recall and F1 exclude gold rejections. T2/test has 9 risks, 66 preserved directions and 5 rejections. Invalid outputs count as errors. Undefined ratios are null. T3 exact match compares the complete JSON trajectory, ignoring object key order.
- `errors.jsonl` lists mismatches. `config.json` includes the local model path and hashes. Review before sharing.

The labels are public. Keep them out of the inference context. The five delayed T2 risks are from one synthetic family. The original single-scan baseline in the archive is not a Qwen result. Model inference must be run locally.

## Attribution

Public ladder derivatives use the [ESBMC-PLC benchmark suite v1.0.0](https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0) by Pierre Dantas, Lucas C. Cordeiro and Waldir Junior under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include renaming, Boolean normalization, refactoring, polarity mutations, deduplication and diagram rendering. See the original notices in the archive. Historical projects retain their respective rights. The root MIT license applies to project code.
