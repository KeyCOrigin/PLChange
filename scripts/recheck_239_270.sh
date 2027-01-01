#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_239_270.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/270-review/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
if [ -n "${PLC239_PAIRS:-}" ] && [ -z "${PLC239:-}" ]; then
    PLC239=$(mktemp -d)
    export PLC239
    trap 'rm -rf "$PLC239"' EXIT
fi
check audit.exp239 --check evidence/239-baseline/result
check audit.exp240 --check evidence/240-history/result
check audit.exp241 --check evidence/241-rules/result
if [ -n "${PLC239_PAIRS:-}" ]; then check audit.exp242 --check evidence/242-repairs/result; else echo "Skip 242-repairs/result (optional)"; fi
if [ -n "${PLC239_PAIRS:-}" ]; then check audit.exp243 --check evidence/243-screens/result; else echo "Skip 243-screens/result (optional)"; fi
if [ -n "${PLC_202:-}" ] && [ -n "${PLC_NEW202:-}" ]; then check audit.exp244 --source --check evidence/244-expanded/source; else echo "Skip 244-expanded/source (optional)"; fi
check audit.exp244 --check evidence/244-expanded/result
if [ "${1:-}" = "--native" ]; then check audit.exp245 --native --check evidence/245-timing/capture; else echo "Skip 245-timing/capture (optional)"; fi
check audit.exp245 --check evidence/245-timing/result
check audit.exp246 --check evidence/246-rehearsal/result
check audit.exp247 --check evidence/247-freeze/result
check audit.exp248 --check evidence/248-transfer/plan
if [ -n "${PLC239_NEW:-}" ]; then check audit.exp249 --source --check evidence/249-unseen/source; else echo "Skip 249-unseen/source (optional)"; fi
check audit.exp249 --check evidence/249-unseen/result
if [ "${1:-}" = "--native" ]; then check audit.exp250 --native --check evidence/250-runtime/capture; else echo "Skip 250-runtime/capture (optional)"; fi
check audit.exp250 --check evidence/250-runtime/result
check audit.exp251 --check evidence/251-blind/result
if [ -n "${PLC239_PAIRS:-}" ]; then check audit.exp252 --check evidence/252-bias/result; else echo "Skip 252-bias/result (optional)"; fi
if [ -n "${PLC239_PAIRS:-}" ]; then check audit.exp253 --plan --check evidence/253-choice/plan; else echo "Skip 253-choice/plan (optional)"; fi
check audit.exp253 --check evidence/253-choice/result
if [ -n "${PLC239_PAIRS:-}" ]; then check audit.exp254 --check evidence/254-contracts/result; else echo "Skip 254-contracts/result (optional)"; fi
check audit.exp255 --check evidence/255-reliability/result
check audit.exp256 --check evidence/256-interleave/result
if [ "${1:-}" = "--native" ]; then check audit.exp257 --native --check evidence/257-phase/capture; else echo "Skip 257-phase/capture (optional)"; fi
check audit.exp257 --check evidence/257-phase/result
check audit.exp258 --check evidence/258-frontier/result
check audit.exp259 --check evidence/259-drift/result
if [ -n "${PLC_202:-}" ] && [ -n "${PLC_NEW202:-}" ] && [ -n "${PLC239_NEW:-}" ]; then check audit.exp260 --check evidence/260-callers/result; else echo "Skip 260-callers/result (optional)"; fi
check audit.exp261 --check evidence/261-drives/result
if [ "${1:-}" = "--native" ]; then check audit.exp262 --native --check evidence/262-runtime/capture; else echo "Skip 262-runtime/capture (optional)"; fi
check audit.exp262 --check evidence/262-runtime/result
check audit.exp263 --check evidence/263-reachability/result
if [ "${1:-}" = "--native" ]; then check audit.exp264 --native --check evidence/264-elapsed/capture; else echo "Skip 264-elapsed/capture (optional)"; fi
check audit.exp264 --check evidence/264-elapsed/result
check audit.exp265 --check evidence/265-thresholds/result
check audit.exp266 --check evidence/266-band/result
if [ "${1:-}" = "--native" ]; then check audit.exp267 --native --check evidence/267-jitter/capture; else echo "Skip 267-jitter/capture (optional)"; fi
check audit.exp267 --check evidence/267-jitter/result
check audit.exp268 --check evidence/268-robust/result
check audit.exp269 --check evidence/269-calibration/result
check audit.exp270 --check evidence/270-review/result
echo 'Offline checks finished for Exp239 through Exp270'
