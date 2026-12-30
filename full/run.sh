#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${MODEL:?Set MODEL to the local Qwen3-VL-8B-Instruct directory}"
tracks=("$@")
if (( $# == 0 )); then tracks=(T1 T2 T3 history micro); fi
python prepare_all.py --tracks "${tracks[@]}"
python evaluate.py --model "$MODEL" --out "${OUT:-results}" --tracks "${tracks[@]}"
python score_all.py --out "${OUT:-results}"
