# PLChange

English · [简体中文](README.zh-CN.md)

[T2 Full218](T2/) replaces the original T2 in both runners. The [v1 archive](PLChange-Exp5D.zip) remains a historical snapshot and supplies T1, T3, history and micro. Model weights are not included.

## Coverage

| Track | Records | Model input | Report |
|---|---:|---|---|
| T1 | 104 | Paired ladder image | Cold-start equivalence, 24 dev and 80 test |
| T2 | 218 | Anonymized rung JSON | Full218, 109 SAFE and 109 UNSAFE |
| T3 | 4 | Compact LD graphs and input traces | Exact scan-by-scan differences, two pairs in two orders |
| history | 25 | Historical LD graphs | Exploratory five-way evidence classification |
| micro | 6,483 | Block parameters, migration policy and input history | Future Q divergence by block type |

The full run makes 6,834 requests. T2/test covers the whole pool with 109 pairs from 76 program variants. There is no separate dev split. Report tracks separately.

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

Run only T2 with MODEL set. Use a fresh output directory when switching versions.

```bash
OUT=results_full218 bash full/run.sh T2
```

## Protocol and outputs

T1 uses images. T2 uses [instructions](T2/prompt.txt) and the old and new programs from blind.jsonl. The runner generates a letter only. For optional action trace scoring see [T2](T2/README.md).

- `full/results/predictions.jsonl` contains raw answers, IDs, token counts and generation seconds, excluding preprocessing.
- metrics.json reports T2 accuracy, pair accuracy, risk precision, recall, F1 and subtype scores. A = UNSAFE, B = SAFE. Invalid responses count as errors.
- `errors.jsonl` lists mismatches. `config.json` includes the local model path and hashes. Review before sharing.

Keep gold labels and pair metadata out of prompts. The 22 T2 subtypes use adapted PLC-Bench programs and synthetic modifications. See [source and license](T2/README.md).

## Attribution

Public ladder derivatives use the [ESBMC-PLC benchmark suite v1.0.0](https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0) by Pierre Dantas, Lucas C. Cordeiro and Waldir Junior under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include renaming, Boolean normalization, refactoring, polarity mutations, deduplication and diagram rendering. See the original notices in the archive. Historical projects retain their respective rights. The root MIT license applies to project code.
