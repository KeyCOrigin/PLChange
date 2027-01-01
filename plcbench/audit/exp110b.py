"""Hold the 20 ms scan rate and extend the cold prelude to the first preset."""
import argparse
from itertools import product
from random import Random
import sys

from ..core.data import ROOT, write
from ..native.networks import capture
from ..networks.sim import logic
from ..verification.retest import distance
from .common import command, jsonl
from .exp100 import execute
from .exp110 import subjects

BASE = ROOT/"evidence/110b-period"


def threshold(net):
    (kind, pt, expr), (sink, hold, wire) = net["blocks"]
    if (kind != "ton" or pt % 20 or pt <= 100 or wire != ["q", 0] or sink not in ("ton", "tof")
            or hold < 100 or any("q" in str(t) for t in expr)):
        raise ValueError("Outside the constant-input threshold experiment")
    word = next(v for v in range(1 << net["ports"]) if logic(expr, v, [0, 0]))
    return pt//20, word


def samples(net):
    cut, word = threshold(net)
    n = cut+4
    times = [i*20 for i in range(n)]
    signals = [word]*n
    yield dict(probe="nominal", cut=cut, times=times, signals=signals)
    ids = {1, 2, cut-2, cut-1, cut, cut+1, cut+2, cut+3}
    ids.update(Random(110).sample(range(1, n), 14))
    for i, delta in product(sorted(ids), (-1, 1)):
        ts = times.copy()
        ts[i] += delta
        yield dict(probe=f"{i}/{delta}", cut=cut, times=ts, signals=signals)


def native(out):
    rows, builds, failed = capture(subjects(), samples)
    jsonl(out/"runs.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(failed=failed, traces=len(rows))


def predicted(net, late, length):
    # Upstream reset cannot reach its long preset in <=4 suffix scans.
    # Downstream reset preserves upstream. TOF follows high immediately; TON cannot expire yet.
    active = "3" if net["blocks"][1][0] == "tof" else "1"
    path = "0"*late + active*(length-late)
    return ["0"*length, path]


def run(out):
    nets = subjects()
    rows = list(execute(nets, BASE/"capture", samples))
    reports = {}
    for k, net in nets.items():
        cut, word = threshold(net)
        trials = [r for r in rows if r["key"] == k]
        for r in trials:
            late = int(r["times"][cut] < 20*cut)
            if not r["equal"] or [p[cut:] for p in r["paths"][1:]] != predicted(net, late, 4):
                raise ValueError("Threshold partition disagrees")
        metrics = []
        for size in range(1, 5):
            possible = [["", *predicted(net, l, size)] for l in (0, 1)]
            d = distance(possible, 0, False)
            actual = distance([[p[cut:cut+size] for p in r["paths"]] for r in trials], 0, False)
            if d != actual:
                raise ValueError("Missing boundary")
            metrics.append(d)
        n = next(i for i, d in enumerate(metrics, 1) if d > 2)
        reports[k] = dict(cut=cut, input=word, samples=len(trials), suffix=n, scans=cut+n,
                          span_ms=(cut+n-1)*20, minimum_distances=metrics)
    jsonl(out/"samples.jsonl.gz", rows)
    jsonl(out/"failures.jsonl.gz", (dict(key=k, suffix=n, nearest=d) for k, v in reports.items()
                                    for n, d in enumerate(v["minimum_distances"], 1) if d <= 2))
    return reports


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
