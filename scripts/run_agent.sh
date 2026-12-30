#!/usr/bin/env bash
# Run only on local weights. The output directory must be new so that failed trials survive.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -lt 1 || $# -gt 2 || -z "$1" || -e "$1" ]]; then
  echo "Usage: bash scripts/run_agent.sh NEW_OUTPUT_DIRECTORY [TASK_PACKAGE]" >&2
  exit 2
fi
if [[ -z "${MODEL_DIR:-}" ]]; then
  echo "Set MODEL_DIR to the pinned local model snapshot." >&2
  exit 2
fi
P="${PYTHON:-python3}"
D="$1"
if [[ $# == 2 ]]; then set -- --package "$2"; else set --; fi
mkdir -p "$D"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$P" -B -m plcbench.discover "$D/discovery" --mode agent --budget 12 --model "$MODEL_DIR" "$@"
"$P" -B -m plcbench.discover "$D/discovery" --check "$@"
hits=$("$P" -c 'import json,sys; print(sum(bool(json.loads(row)["witness"]) for row in open(sys.argv[1])))' "$D/discovery/episodes.jsonl")
if [[ "$hits" == 0 ]]; then
  echo "No witness found. Discovery data saved, no repair attempted."
  exit 0
fi
"$P" -B -m plcbench.repair "$D/discovery" "$D/repair" --grammar boolean --budget 8 --model "$MODEL_DIR" "$@"
"$P" -B -m plcbench.patches "$D/discovery" "$D/repair" "$D/patches" "$@"
