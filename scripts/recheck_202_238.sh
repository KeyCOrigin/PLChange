#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_202_238.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/238-review/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
check audit.exp202 --check evidence/202-baseline/result
check audit.exp203 --plan --check evidence/203-manifests/plan
if [ -n "${PLC_202:-}" ]; then check audit.exp203 --check evidence/203-manifests/result; fi
if [ -n "${PLC_202:-}" ]; then check audit.exp204 --check evidence/204-scope/result; fi
if [ -n "${PLC_202:-}" ]; then check audit.exp205 --source --check evidence/205-shared/source; fi
check audit.exp205 --check evidence/205-shared/result
if [ -n "${PLC_202:-}" ]; then check audit.exp206 --check evidence/206-removal/result; fi
if [ "${1:-}" = "--native" ]; then check audit.exp207 --native --check evidence/207-runtime/capture; fi
check audit.exp207 --check evidence/207-runtime/result
if [ -n "${PLC_202:-}" ]; then check audit.exp208 --source --check evidence/208-calendar/source; fi
if [ "${1:-}" = "--native" ]; then check audit.exp208 --native --check evidence/208-calendar/capture; fi
check audit.exp208 --check evidence/208-calendar/result
if [ -n "${PLC_202:-}" ]; then check audit.exp209 --source --check evidence/209-pins/source; fi
if [ "${1:-}" = "--native" ]; then check audit.exp209 --native --check evidence/209-pins/capture; fi
check audit.exp209 --check evidence/209-pins/result
if [ "${1:-}" = "--native" ]; then check audit.exp210 --native --check evidence/210-paired/capture; fi
check audit.exp210 --check evidence/210-paired/result
check audit.exp211 --plan --check evidence/211-forecast/plan
check audit.exp211 --check evidence/211-forecast/result
check audit.exp212 --check evidence/212-choice/result
check audit.exp213 --check evidence/213-reliability/result
check audit.exp214 --check evidence/214-prune/result
check audit.exp215 --prepare --check evidence/215-transfer/bank
check audit.exp215 --check evidence/215-transfer/result
check audit.exp216 --plan --check evidence/216-screen/plan
if [ "${1:-}" = "--native" ]; then check audit.exp216 --native --check evidence/216-screen/capture; fi
check audit.exp216 --check evidence/216-screen/result
check audit.exp217 --check evidence/217-freeze/result
check audit.exp218 --plan --check evidence/218-holdout/plan
if [ -n "${PLC_NEW202:-}" ]; then check audit.exp218 --check evidence/218-holdout/result; fi
if [ -n "${PLC_NEW202:-}" ]; then check audit.exp219 --source --check evidence/219-unseen/source; fi
check audit.exp219 --check evidence/219-unseen/result
if [ "${1:-}" = "--native" ]; then check audit.exp220 --native --check evidence/220-native/capture; fi
check audit.exp220 --check evidence/220-native/result
if [ -n "${PLC_NEW202:-}" ]; then check audit.exp221 --source --check evidence/221-calendar/source; fi
if [ "${1:-}" = "--native" ]; then check audit.exp221 --native --check evidence/221-calendar/capture; fi
check audit.exp221 --check evidence/221-calendar/result
if [ -n "${PLC_NEW202:-}" ]; then check audit.exp222 --source --check evidence/222-pin-audit/source; fi
if [ "${1:-}" = "--native" ]; then check audit.exp222 --native --check evidence/222-pin-audit/capture; fi
check audit.exp222 --check evidence/222-pin-audit/result
check audit.exp223 --plan --check evidence/223-defects/plan
if [ "${1:-}" = "--native" ]; then check audit.exp223 --native --check evidence/223-defects/capture; fi
check audit.exp223 --check evidence/223-defects/result
check audit.exp224 --prepare --check evidence/224-strategies/bank
check audit.exp224 --check evidence/224-strategies/result
check audit.exp225 --check evidence/225-timing/result
check audit.exp226 --check evidence/226-reuse/result
if [ -n "${PLC_202:-}" ] && [ -n "${PLC_PATCH:-}" ] && [ -n "${PLC_NEW202:-}" ]; then check audit.exp227 --check evidence/227-methods/result; fi
if [ "${1:-}" = "--native" ]; then check audit.exp228 --native --check evidence/228-lifetime/capture; fi
check audit.exp228 --check evidence/228-lifetime/result
if [ -n "${PLC_PATCH:-}" ] && [ -n "${PLC_NEW202:-}" ]; then check audit.exp229 --check evidence/229-external/result; fi
if [ "${1:-}" = "--native" ]; then check audit.exp230 --native --check evidence/230-events/capture; fi
check audit.exp230 --check evidence/230-events/result
check audit.exp230 --audit --check evidence/230-events/cost
if [ "${1:-}" = "--native" ]; then check audit.exp231 --native --check evidence/231-probes/capture; fi
check audit.exp231 --check evidence/231-probes/result
if [ -n "${PLC_PATCH:-}" ] && [ -n "${PLC_NEW202:-}" ]; then check audit.exp232 --source --check evidence/232-entries/source; fi
if [ "${1:-}" = "--native" ]; then check audit.exp232 --native --check evidence/232-entries/capture; fi
check audit.exp232 --check evidence/232-entries/result
check audit.exp233 --check evidence/233-healthy/result
if [ "${1:-}" = "--native" ]; then check audit.exp234 --native --check evidence/234-delayed/capture; fi
check audit.exp234 --check evidence/234-delayed/result
check audit.exp234 --audit --check evidence/234-delayed/cost
if [ -n "${PLC_NEW202:-}" ]; then check audit.exp235 --source --check evidence/235-cadence/plan; fi
if [ "${1:-}" = "--native" ]; then check audit.exp235 --native --check evidence/235-cadence/capture; fi
check audit.exp235 --check evidence/235-cadence/result
check audit.exp235 --audit --check evidence/235-cadence/cost
check audit.exp236 --check evidence/236-logger/result
check audit.exp237 --check evidence/237-tool/result
check audit.exp238 --check evidence/238-review/result
echo "Offline project and strategy checks passed"
