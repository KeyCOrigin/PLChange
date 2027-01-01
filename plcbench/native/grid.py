"""Exhaust small timestamp products on the compiled library without the interval solver."""
from itertools import accumulate, product

from ..core.data import ROOT, write
from ..audit.common import command, jsonl
from .capture import build
from .graph import first

GRID = ROOT / "evidence/97-time"
WORDS = ("111111", "100000", "101111", "110011", "101000", "011110", "001001", "100110")


def experiments():
    for name, pt, word in product(("TON", "TOF"), (0, 1, 3, 4, 5, 8, 9), WORDS):
        for cut in (2, 3):
            inputs = list(map(int, word))
            yield dict(block=name, pt_ms=pt, prefix=inputs[:cut], suffix=inputs[cut:], gap=[3, 5])


def schedules():
    return [list(accumulate(ds, initial=0)) for ds in product((3, 4, 5), repeat=5)]


def run(out):
    rows = []
    clocks = schedules()
    with build() as (rt, meta):
        for r in experiments():
            cfg = (r["block"], 0, 0, r["pt_ms"], 4)
            trials = []
            for ts in clocks:
                t = rt.trace(cfg, r["prefix"], "reset", r["suffix"], ts)
                trials.append([t["q"], t["left"], t["right"], first(t["left"], t["right"])])
            rows.append(dict(case=r, trials=trials))
        write(out / "toolchain.json", meta)
    jsonl(out / "schedules.jsonl.gz", clocks)
    jsonl(out / "runs.jsonl.gz", rows)
    return dict(cases=len(rows), clocks=len(clocks), n=len(rows)*len(clocks))


if __name__ == "__main__":
    command(run, __doc__)
