"""Exp92: replay the same hold with different intermediate timestamps."""
from itertools import product

from ..audit.common import command, jsonl
from ..core.data import ROOT, dump, sha, write
from .capture import build
from .graph import config

CLOCK = ROOT / "evidence/92-clock"


def cases():
    for name, dt, hold in product(("TON", "TOF"), (10, 20, 50, 100), range(3)):
        pts = [0, 1] + [i*dt+j for i in (1, 2, 5) for j in (-1, 0, 1)]
        onset = int(name == "TOF")
        prefix = [1] * onset + [1 - onset] * (hold + 1)
        cut = len(prefix)
        for pt in pts:
            suffix = [1 - onset] * 12
            row = dict(block=name, pt_ms=pt, scan_ms=dt, prefix=prefix, suffix=suffix, policy="reset")
            group = sha(dump(row).encode())[:16]
            shifts = [(0, 0)]
            for pos in sorted({onset + 1, cut}):
                shifts.extend((pos, d) for d in (1, -1, dt//4, -(dt//4)))
            for pos, delta in shifts:
                times = [i*dt for i in range(cut + len(suffix))]
                times[pos] += delta
                yield dict(row, group=group, id=f"{group}-{pos}-{delta}", times=times, pos=pos, delta=delta)


def run(out):
    with build() as (rt, info):
        items = [dict(id=r["id"], **rt.trace(config(r), r["prefix"], "reset", r["suffix"], r["times"]))
                 for r in cases()]
    jsonl(out / "native.jsonl.gz", items)
    write(out / "toolchain.json", info)
    return dict(n=len(items))


if __name__ == "__main__":
    command(run, __doc__)
