#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_122_138.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/138-dispatch/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
check audit.exp122 --check evidence/122-intake/plan
if [ "${1:-}" = "--native" ]; then check audit.exp123 --native --check evidence/123-reach/capture; fi
check audit.exp123 --check evidence/123-reach/result
if [ "${1:-}" = "--native" ]; then check audit.exp123b --native --check evidence/123b-boundary/capture; fi
check audit.exp123b --check evidence/123b-boundary/result
if [ "${1:-}" = "--native" ]; then check audit.exp123c --native --check evidence/123c-window/capture; fi
check audit.exp123c --check evidence/123c-window/result
if [ -n "${PLC_CACHE:-}" ] && [ -n "${PLC_CACHE_NEW:-}" ]; then check audit.exp124 --old "$PLC_CACHE" --recent "$PLC_CACHE_NEW" --check evidence/124-context/extraction; fi
if [ "${1:-}" = "--native" ]; then check audit.exp125 --native --check evidence/125-regression/capture; fi
check audit.exp125 --check evidence/125-regression/result
if [ -n "${PLC_CACHE_THIRD:-}" ]; then check audit.exp124 --unseen "$PLC_CACHE_THIRD" --check evidence/126-intake/extraction; fi
if [ "${1:-}" = "--native" ]; then check audit.exp125 --holdout --native --check evidence/127-transfer/capture; fi
check audit.exp125 --holdout --check evidence/127-transfer/result
check audit.exp128 --check evidence/128-sensors
check audit.exp128b --check evidence/128b-reduce
if [ "${1:-}" = "--native" ]; then check audit.exp129 --native --check evidence/129-threshold/capture; fi
check audit.exp129 --check evidence/129-threshold/result
check audit.exp130 --check evidence/130-cost/result
check audit.exp131 --check evidence/131-intake/plan
if [ -n "${PLC_CACHE_FOURTH:-}" ]; then check audit.exp124 --fourth --unseen "$PLC_CACHE_FOURTH" --check evidence/132-fourth/extraction; fi
if [ "${1:-}" = "--native" ]; then check audit.exp125 --fourth --native --check evidence/133-transfer/capture; fi
check audit.exp125 --fourth --check evidence/133-transfer/result
check probes.route_price --plan --check evidence/134-local/plan
check probes.route_price --check evidence/134-local/result
if [ -n "${PLC_CACHE_FOURTH:-}" ]; then check audit.exp135 --cache "$PLC_CACHE_FOURTH" --check evidence/135-source/binding; fi
if [ "${1:-}" = "--native" ]; then check audit.exp135 --native --check evidence/135-source/capture; fi
check audit.exp135 --check evidence/135-source/result
if [ "${1:-}" = "--native" ]; then check audit.exp136 --native --check evidence/136-topologies/capture; fi
check audit.exp136 --check evidence/136-topologies/result
check audit.exp137 --check evidence/137-certificate
check audit.exp138 --check evidence/138-dispatch
"$py" -B -S -m plcbench.verification.dispatch
"$py" -B -S -m plcbench.verification.dispatch 334-ready-high-fall:0=00000111 125-ready-high-fall:224=00000000011
