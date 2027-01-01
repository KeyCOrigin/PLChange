#!/bin/sh
# Offline replay. Optional native compilation and source-cache passes are local only.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_167_201.sh [--native]' >&2; exit 2 ;;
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
manifest = Path("evidence/201-scancheck/raw.sha256").read_text().splitlines()
for row in manifest:
    digest, name = row.split(maxsplit=1)
    if sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed input: {name}")
print(len(manifest), "archived model, intake, extraction and native files verified")
PY
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp167 --source --check evidence/167-baseline/source; fi
check audit.exp167 --check evidence/167-baseline/result
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp168 --source --check evidence/168-syntax/source; fi
check audit.exp168 --check evidence/168-syntax/result
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp169 --source --check evidence/169-cones/source; fi
check audit.exp169 --check evidence/169-cones/result
if [ "${1:-}" = "--native" ]; then check audit.exp170 --native --check evidence/170-calibration/capture; fi
check audit.exp170 --check evidence/170-calibration/result
if [ -n "${PLC_PROJECTS:-}" ]; then check audit.exp171 --source --check evidence/171-extended/source; fi
check audit.exp171 --check evidence/171-extended/result
if [ "${1:-}" = "--native" ]; then check audit.exp172 --native --check evidence/172-line/capture; fi
check audit.exp172 --check evidence/172-line/result
check audit.exp173 --check evidence/173-freeze/result
if [ "${1:-}" = "--native" ]; then check audit.exp174 --native --check evidence/174-waveforms/capture; fi
check audit.exp174 --check evidence/174-waveforms/result
check audit.exp175 --prepare --check evidence/175-routes/bank
check audit.exp175 --check evidence/175-routes/result
check audit.exp175 --plan --check evidence/175-routes/plan
check audit.exp175 --freeze --check evidence/175-routes/frozen
check audit.exp176 --check evidence/176-replay/result
check audit.exp176b --check evidence/176b-channels/result
check audit.exp176c --predict --check evidence/176c-bound/predictions
check audit.exp176c --check evidence/176c-bound/result
check audit.exp176d --predict --check evidence/176d-refine/predictions
check audit.exp176d --check evidence/176d-refine/result
check audit.exp177 --check evidence/177-intake/plan
if [ -n "${PLC_SEVENTH:-}" ]; then check audit.exp178 --source --check evidence/178-blind/source; fi
check audit.exp178 --check evidence/178-blind/result
if [ "${1:-}" = "--native" ]; then check audit.exp179 --native --check evidence/179-blind-waveforms/capture; fi
check audit.exp179 --check evidence/179-blind-waveforms/result
check audit.exp180 --prepare --check evidence/180-blind-routes/bank
check audit.exp180 --check evidence/180-blind-routes/result
check audit.exp180 --plan --check evidence/180-blind-routes/plan
check audit.exp180 --freeze --check evidence/180-blind-routes/frozen
check audit.exp181 --check evidence/181-blind-replay/result
check audit.exp182 --check evidence/182-scope/result
if [ "${1:-}" = "--native" ]; then check audit.exp183 --native --check evidence/183-initial/capture; fi
check audit.exp183 --check evidence/183-initial/result
check audit.exp184 --predict --check evidence/184-depth/predictions
check audit.exp184 --check evidence/184-depth/result
if [ "${1:-}" = "--native" ]; then check audit.exp185 --native --check evidence/185-phase/capture; fi
check audit.exp185 --check evidence/185-phase/result
check audit.exp186 --predict --check evidence/186-uncertainty/predictions
check audit.exp186 --check evidence/186-uncertainty/result
check audit.exp187 --check evidence/187-intake/plan
if [ -n "${PLC_EIGHTH:-}" ]; then check audit.exp188 --source --check evidence/188-supplement/source; fi
check audit.exp188 --check evidence/188-supplement/result
if [ "${1:-}" = "--native" ]; then check audit.exp189 --native --check evidence/189-supplement-waveforms/capture; fi
check audit.exp189 --check evidence/189-supplement-waveforms/result
check audit.exp190 --prepare --check evidence/190-supplement-routes/bank
check audit.exp190 --check evidence/190-supplement-routes/result
check audit.exp190 --plan --check evidence/190-supplement-routes/plan
check audit.exp190 --freeze --check evidence/190-supplement-routes/frozen
check audit.exp191 --check evidence/191-supplement-replay/result
check audit.exp192 --predict --check evidence/192-graphs/predictions
check audit.exp192 --check evidence/192-graphs/result
check audit.exp192b --prepare --check evidence/192b-local/bank
check audit.exp192b --check evidence/192b-local/result
check audit.exp192b --plan --check evidence/192b-local/plan
check audit.exp192b --freeze --check evidence/192b-local/frozen
check audit.exp193 --predict --check evidence/193-settings/predictions
check audit.exp193 --check evidence/193-settings/result
check audit.exp194 --check evidence/194-local-score/result
check audit.exp195 --check evidence/195-timing/result
if [ -n "${PLC_SEVENTH:-}" ] && [ -n "${PLC_EIGHTH:-}" ] && [ -n "${PLC_EXTRA:-}" ]; then check audit.exp196 --source --check evidence/196-bindings/source; fi
check audit.exp196 --check evidence/196-bindings/result
if [ "${1:-}" = "--native" ]; then check audit.exp197 --native --check evidence/197-linked-waveforms/capture; fi
check audit.exp197 --check evidence/197-linked-waveforms/result
check audit.exp198 --prepare --check evidence/198-clears/plan
if [ "${1:-}" = "--native" ]; then check audit.exp198 --native --check evidence/198-clears/capture; fi
check audit.exp198 --check evidence/198-clears/result
check audit.exp199 --check evidence/199-reveal/result
check audit.exp200 --check evidence/200-joint/result
check audit.exp201 --check evidence/201-scancheck/result
for phase in known stable vary
do
    "$py" -B -S -m plcbench.verification.scancheck --demo "$phase" --audit > /dev/null
done
echo "Offline scan and feedback checks passed"
