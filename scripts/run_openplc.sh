#!/usr/bin/env bash
# Reproduce the last regression with local weights. Preserve unsuccessful work and stop on errors.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 1 || -z "$1" || -e "$1" ]]; then
  echo "Usage: bash scripts/run_openplc.sh NEW_DIRECTORY" >&2
  exit 2
fi
if [[ -z "${MODEL_DIR:-}" ]]; then
  echo "Set MODEL_DIR to the pinned local Qwen snapshot." >&2
  exit 2
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
P="${PYTHON:-python3}"
out=$1
mkdir -p "$out"
for split in development transfer; do
  "$P" -B -m plcbench.ldagent run "$out/$split-model" --mode probe --budget 8 \
      --split "$split" --model "$MODEL_DIR"
  "$P" -B -S -m plcbench.ldagent verify "$out/$split-model"
done
for project in latch switches conveyor; do
  split=development
  if [[ "$project" == conveyor ]]; then split=transfer; fi
  "$P" -B -S -m plcbench.ldagent restore "$out/$split-model" "$project" "$out/packages/$project"
done
