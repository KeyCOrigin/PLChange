#!/usr/bin/env bash
# Use the fixed upstream development split; never load gold while selecting tools.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MODEL_DIR:?set MODEL_DIR to a local Qwen2.5-0.5B-Instruct snapshot}"
PYTHON="${PYTHON:-python3}"
ids=()
while IFS= read -r key; do ids+=("$key"); done < <("$PYTHON" -c '
import json
from plcbench.workspace import archived
for key, files in archived().items():
    if json.loads(files["source.json"])["split"] == "dev":
        print(key)')
[[ "${#ids[@]}" == 24 ]]
export HF_HUB_OFFLINE=1
"$PYTHON" -m plcbench suite "$1" --ids "${ids[@]}" --model "$MODEL_DIR" --protocol "${2:-open}" --budget 12
