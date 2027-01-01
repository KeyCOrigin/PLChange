"""Relax input synchrony and find one-scan changes that reverse block attribution."""
import argparse
from collections import Counter
from itertools import product
import sys

from ..core.data import ROOT, write
from ..native.networks import networks, capture
from ..networks.sim import simulate, difference
from ..probes.hypotheses import BASE as PULSES, job
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp100 import execute, stats
from .exp102 import BASE as SCANS

BASE = ROOT / "evidence/104-coupling"


def switches():
    check_native(SCANS/"result")
    results = read_rows(SCANS/"result/results.jsonl.gz")
    for group in grouped(results, lambda r: (r["key"], r["base"])).values():
        base = group[0]
        status = list(map(bool, base["first"]))
        if sum(status) != 1:
            continue
        for alt in group[1:]:
            if list(map(bool, alt["first"])) == status[::-1]:
                pos = alt["position"]
                if (base["signals"] != alt["signals"] or base["delta"] or
                        sum(abs(x-y) for x, y in zip(base["times"], alt["times"])) != 1):
                    raise ValueError("Confounded intervention")
                yield dict(key=base["key"], base=base["base"], alt=alt["probe"], position=pos,
                           cut=base["cut"], signals=base["signals"], times=[base["times"], alt["times"]],
                           first=[base["first"], alt["first"]], paths=[base["paths"], alt["paths"]])
                break


def subject():
    check_native(PULSES/"result")
    target, = [r["key"] for r in read_rows(PULSES/"result/opportunities.jsonl.gz") if not r["hits"]]
    net = networks()[1][target]
    if net["ports"] != 2:
        raise ValueError("Expected two inputs")
    return {target: net}


def regime(off, on):
    if off in (0, 3) and on in (0, 3):
        return "tied"
    if off == on:
        return "constant_opposite"
    return "complement" if off ^ on == 3 else "one_fixed"


def relaxed(net):
    for off, on in product(range(4), repeat=2):
        for a, b, d in product(range(8), range(8), range(5)):
            code = f"{off}{on}{a}{b}{d}"
            sample = job(net, "1"+code[2:])
            words = [on if x else off for x in sample["signals"]]
            yield dict(sample, probe=code, signals=words, regime=regime(off, on))


def cases(net):
    witness = None
    for r in relaxed(net):
        if witness is None:
            paths = [simulate(net, r["signals"], r["times"], r["cut"], mask) for mask in (0, 1)]
            if difference(*paths, r["cut"]):
                witness = r
        yield r
    if witness:
        for i, delta in product(range(1, 16), (-1, 1)):
            times = witness["times"].copy()
            times[i] += delta
            yield dict(witness, probe=f"{witness['probe']}:{i}:{delta}", regime="jitter", times=times)


def native(out):
    rows, builds, failed = capture(subject(), cases)
    jsonl(out / "runs.jsonl.gz", rows)
    write(out / "build.json", builds)
    return dict(failed=failed, probes=len(rows))


def run(out):
    subjects = subject()
    key, = subjects
    rows = list(execute(subjects, BASE / "capture", cases))
    if not all(r["equal"] for r in rows) or len(rows) < 5120:
        raise ValueError("Invalid capture")
    by_code = {r["probe"]: r for r in rows}
    tests = []
    for r in read_rows(PULSES/"result/evaluations.jsonl.gz"):
        if r["key"] != key:
            continue
        code = r["code"]
        # Drive bit 0 from the original pulse. Flip bit 1 only.
        off_on = "21" if code[0] == "1" else "12"
        changed = by_code[off_on+code[1:4]]
        first = changed["first"][0]
        tests.append(dict(method=r["method"], rank=r["rank"], code=code, altered=changed["probe"],
                          original=r["observed"], actual=first, exact=first==int(code[-1])))
    pairs = list(switches())
    jsonl(out / "swaps.jsonl.gz", pairs)
    jsonl(out / "runs.jsonl.gz", rows)
    jsonl(out / "retarget.jsonl.gz", tests)
    jsonl(out / "failures.jsonl.gz", (r for r in tests if not r["exact"]))
    witness = next((r for r in rows if r["first"][0]), None)
    rate = {k: stats(v) for k, v in grouped(rows, lambda r: r["regime"]).items()}
    return dict(regimes=rate, structures_swapped=len({p["key"] for p in pairs}), swaps=len(pairs),
                target=key, witness=witness, jitter_first=dict(Counter(str(r["first"][0]) for r in rows
                                                                         if r["regime"]=="jitter")),
                retarget={m: dict(hit=sum(bool(r["actual"]) for r in v), exact=sum(r["exact"] for r in v))
                          for m, v in grouped(tests, lambda r: r["method"]).items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
