#!/bin/sh
# Portable replay from Git. Native and source-cache checks never fetch or invoke a model.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_97_107.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/107b-history/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived measurement and intake files verified")
PY
if [ "${1:-}" = "--native" ]; then
    check native.grid --check evidence/97-time/capture
    check native.networks --check evidence/100-networks/capture
    check networks.parameters --native --check evidence/101-parameters/capture
    check audit.exp102 --native --check evidence/102-scans/capture
    check probes.hypothesis_score --native --check evidence/103-hypotheses/capture
    check audit.exp104 --native --check evidence/104-coupling/capture
fi
if [ -n "${PLC_CACHE:-}" ]; then
    echo "Re-extracting from local source cache"
    "$py" -B -S -m plcbench.networks.intake --cache "$PLC_CACHE" --check evidence/100-networks/extraction
    "$py" -B -S -m plcbench.networks.parameters --cache "$PLC_CACHE" --check evidence/101-parameters/extraction
fi
check audit.exp97 --check evidence/97-time/result
check audit.exp98 --check evidence/98-jitter
check audit.exp99 --check evidence/99-intake/plan
check audit.exp100 --check evidence/100-networks/result
check networks.parameters --check evidence/101-parameters/result
check audit.exp102 --check evidence/102-scans/result
check probes.hypotheses --check evidence/103-hypotheses/plan
check probes.hypothesis_score --check evidence/103-hypotheses/result
check audit.exp104 --check evidence/104-coupling/result
check probes.missing_time --check evidence/105-missing-time/plan
check probes.missing_score --check evidence/105-missing-time/result
check audit.exp106 --check evidence/106-queries
check audit.exp107 --check evidence/107-readings
check audit.exp107b --check evidence/107b-history
"$py" -B -S -m plcbench.verification.reset_history <evidence/107b-history/example.jsonl
