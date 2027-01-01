#!/bin/sh
# Recompute results on the frozen captures. Optional rebuild uses the local MATIEC toolchain.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    --native|"") ;;
    *) echo 'Usage: sh scripts/recheck_91_96.sh [--native]' >&2; exit 2 ;;
esac
python_bin=${PYTHON:-python3}
check() {
    module=$1
    shift
    echo "plcbench.$module $*"
    "$python_bin" -B -S -m "plcbench.$module" "$@"
}
"$python_bin" -B -S -V
"$python_bin" -B -S -m unittest discover -s tests -v
"$python_bin" -B -S - <<'PY'
from pathlib import Path
from hashlib import sha256
for row in Path("evidence/96-faults/raw.sha256").read_text().splitlines():
    value, path = row.split(maxsplit=1)
    if sha256(Path(path).read_bytes()).hexdigest() != value:
        raise ValueError(f"Changed raw measurement: {path}")
print("Native and model measurements verified")
PY
if [ "${1:-}" = "--native" ]; then
    check native.capture --check evidence/91-native/capture
    check native.clocks --check evidence/92-clock/capture
    check native.sensors --check evidence/94b-sensors/capture
    check native.collab --check evidence/95-collab/capture
fi
check audit.exp91 --initial --check evidence/91-initial/result
check audit.exp91 --check evidence/91-native/result
check audit.exp92 --check evidence/92-clock/result
check audit.exp93 --check evidence/93-unknown
check audit.exp94 --check evidence/94-closure
check audit.exp94b --check evidence/94b-sensors/result
check probes.collab_plan --check evidence/95-collab/plan
check probes.collab_verify --check evidence/95-collab/oracle
check probes.collab_score --check evidence/95-collab/result
check probes.relay --plan --check evidence/95b-relay/plan
check probes.relay --check evidence/95b-relay/result
check audit.exp96 --check evidence/96-faults
