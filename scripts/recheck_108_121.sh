#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_108_121.sh [--native]' >&2; exit 2 ;;
esac
py=${PYTHON:-python3}
check() {
    module=$1
    shift
    echo "plcbench.$module $*"
    "$py" -B -S -m "plcbench.$module" "$@"
}
"$py" -B -S -V
"$py" -B -S -m unittest discover -s tests
"$py" -B -S - <<'PY'
from pathlib import Path
from hashlib import sha256
manifest = Path("evidence/121b-proof/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
if [ -n "${PLC_CACHE:-}" ]; then
    "$py" -B -S -m plcbench.networks.study --cache "$PLC_CACHE" --check evidence/112a-regression/extraction
fi
if [ -n "${PLC_CACHE_NEW:-}" ]; then
    "$py" -B -S -m plcbench.networks.study --holdout --cache "$PLC_CACHE_NEW" --check evidence/112b-holdout/extraction
fi
check audit.exp108 --check evidence/108-conflicts
check audit.exp109 --check evidence/109-selection
if [ "${1:-}" = "--native" ]; then check audit.exp110 --native --check evidence/110-retest/capture; fi
check audit.exp110 --check evidence/110-retest/result
if [ "${1:-}" = "--native" ]; then check audit.exp110b --native --check evidence/110b-period/capture; fi
check audit.exp110b --check evidence/110b-period/result
check audit.exp111 --check evidence/111-intake/plan
if [ "${1:-}" = "--native" ]; then check networks.study --native --check evidence/112a-regression/capture; fi
check networks.study --check evidence/112a-regression/result
if [ "${1:-}" = "--native" ]; then check networks.study --holdout --native --check evidence/112b-holdout/capture; fi
check networks.study --holdout --check evidence/112b-holdout/result
if [ "${1:-}" = "--native" ]; then check audit.exp113 --native --check evidence/113a-campaign/capture; fi
check audit.exp113 --check evidence/113a-campaign/result
if [ "${1:-}" = "--native" ]; then check audit.exp113 --holdout --native --check evidence/113b-campaign/capture; fi
check audit.exp113 --holdout --check evidence/113b-campaign/result
check probes.retest_rank --plan --check evidence/114-local/plan
check probes.retest_rank --check evidence/114-local/result
check probes.retest_rotate --plan --check evidence/114b-rotate/plan
check probes.retest_rotate --check evidence/114b-rotate/result
check audit.exp115 --check evidence/115-bits
check audit.exp116 --check evidence/116-repeats
check audit.exp117 --plan --check evidence/117-synthesis/plan
if [ "${1:-}" = "--native" ]; then check audit.exp117 --native --check evidence/117-synthesis/capture; fi
check audit.exp117 --check evidence/117-synthesis/result
check audit.exp118 --check evidence/118-bound
if [ "${1:-}" = "--native" ]; then check audit.exp118b --native --check evidence/118b-memory/capture; fi
check audit.exp118b --check evidence/118b-memory/result
check audit.exp119 --check evidence/119-interactive
if [ "${1:-}" = "--native" ]; then check audit.exp120 --native --check evidence/120-presets/capture; fi
check audit.exp120 --check evidence/120-presets/result
if [ "${1:-}" = "--native" ]; then check audit.exp121 --native --check evidence/121-transfer/capture; fi
check audit.exp121 --check evidence/121-transfer/result
check audit.exp121b --check evidence/121b-proof
"$py" -B -S -m plcbench.verification.active_logs < evidence/109-selection/example.jsonl
while IFS= read -r request; do
    printf '%s\n' "$request" | "$py" -B -S -m plcbench.verification.strategy
done < evidence/119-interactive/example.jsonl
"$py" -B -S -m plcbench.verification.heartbeat 00000000 04440000
