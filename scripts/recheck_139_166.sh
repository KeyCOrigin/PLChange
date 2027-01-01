#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_139_166.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/166-preflight/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
check audit.exp139 --check evidence/139-projects/plan
if [ -n "${PLC_CACHE_NEW:-}" ] && [ -n "${PLC_CACHE_FOURTH:-}" ]; then check audit.exp140 --extract --check evidence/140-binding/extraction; fi
check audit.exp140 --check evidence/140-binding/result
if [ -n "${PLC_CACHE_NEW:-}" ] && [ -n "${PLC_CACHE_FOURTH:-}" ]; then check audit.exp141 --mutate --check evidence/141-conflicts/mutations; fi
check audit.exp141 --check evidence/141-conflicts/result
check audit.exp141b --check evidence/141b-accounting/result
if [ -n "${PLC_CACHE_NEW:-}" ] && [ -n "${PLC_CACHE_FOURTH:-}" ]; then check audit.exp142 --extract --check evidence/142-rebuild/extraction; fi
check audit.exp142 --check evidence/142-rebuild/result
check audit.exp143 --prepare --check evidence/143-screen/bank
check audit.exp143 --check evidence/143-screen/result
check audit.exp144 --check evidence/144-oracle/result
check audit.exp145 --predict --check evidence/145-preview/prediction
check audit.exp145 --check evidence/145-preview/result
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp146 --extract --check evidence/146-projects/extraction; fi
check audit.exp146 --check evidence/146-projects/result
if [ "${1:-}" = "--native" ]; then check audit.exp147 --native --check evidence/147-native/capture; fi
check audit.exp147 --prepare --check evidence/147-native/bank
check audit.exp147 --predict --check evidence/147-native/result
check probes.forecast --plan --check evidence/148-forecast/plan
check probes.forecast --check evidence/148-forecast/result
check audit.exp149 --check evidence/149-evaluation/result
check audit.exp150 --check evidence/150-supplement/plan
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.supplement extract --check evidence/151-coverage/extraction; fi
check audit.supplement coverage --check evidence/151-coverage/result
if [ "${1:-}" = "--native" ]; then check audit.supplement native --check evidence/152-native/capture; fi
check audit.supplement prepare --check evidence/152-native/bank
check audit.supplement predict --check evidence/152-native/result
check audit.supplement plan --check evidence/153-forecast/plan
check audit.supplement freeze --check evidence/153-forecast/result
check audit.supplement evaluate --check evidence/154-evaluation/result
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp155 --extract --check evidence/155-station/extraction; fi
if [ "${1:-}" = "--native" ]; then check audit.exp155 --native --check evidence/155-station/capture; fi
check audit.exp155 --check evidence/155-station/result
check audit.exp156 --prepare --check evidence/156-permissions/bank
check audit.exp156 --check evidence/156-permissions/result
check audit.exp157 --check evidence/157-stress/result
check audit.exp158 --check evidence/158-reuse/result
check audit.exp159 --check evidence/159-witness/result
check audit.exp160 --check evidence/160-lower-bound/result
check audit.exp161 --check evidence/161-guard/result
check audit.exp162 --predict --check evidence/162-triples/predictions
check audit.exp162 --check evidence/163-geometry/result
check audit.exp164 --check evidence/164-third/result
check audit.exp165 --check evidence/165-latency/result
check audit.exp166 --check evidence/166-preflight/result
"$py" -B -S -m plcbench.verification.preflight --case gated.ready --audit > /dev/null
"$py" -B -S -m plcbench.verification.preflight --case gated.invalid --audit > /dev/null
echo "Offline preflight cases passed"
