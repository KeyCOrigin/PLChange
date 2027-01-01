"""Bound the output information after one of two cascaded rising-edge memories is cleared."""
from itertools import product

from ..core.data import ROOT
from ..networks.chains import refs
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp113 import BLIND
from .exp117 import BASE as SEARCH, subjects

BASE = ROOT/"evidence/118-bound"


def eligible(net):
    b = net["blocks"]
    return (len(b) == 3 and not any(i in (1, 2) for i in refs(b[0][2]))
            and b[1:] == [["r_trig", 0, ["q", 0]], ["r_trig", 0, ["q", 1]]])


def chains():
    check_native(SEARCH/"result")
    nets = subjects()
    hold = {r["key"]: nets[r["key"]] for r in read_rows(SEARCH/"result/remaining.jsonl.gz")}
    if not hold or not all(map(eligible, hold.values())):
        raise ValueError("Outside the cascade claim")
    return hold


def cascade(m, n, inputs):
    path = []
    for x in inputs:
        a = x & (1-m)
        b = a & (1-n)
        m, n = x, a
        path.extend([a, b])
    return dict(state=[m, n], bits=path)


def inspect(m, n, inputs):
    left = cascade(0, n, inputs)
    right = cascade(m, 0, inputs)
    where = [j for j, (a, b) in enumerate(zip(left["bits"], right["bits"])) if a != b]
    common = list(left["bits"])
    if where:
        common[where[0]] ^= 1
    if left["state"] != right["state"] or any(
            sum(a != b for a, b in zip(common, w["bits"])) > 1 for w in [left, right]):
        raise ValueError("The proposed upper bound failed")
    return dict(memory=[m, n], incoming=inputs, left=left, right=right, common=common, distance=len(where))


def distance(a, b):
    return sum((int(x)^int(y)).bit_count() for x, y in zip(a, b, strict=True))


def run(out):
    table = [inspect(m, n, [x, y]) for m, n, x, y in product((0, 1), repeat=4)]
    keys = set(chains())
    observations = []
    for base, file in [(BLIND, "native"), (SEARCH, "runs")]:
        check_native(base/"capture")
        for r in read_rows(base/f"capture/{file}.jsonl.gz"):
            if r["key"] not in keys:
                continue
            x, y = r["paths"][2:]
            d = distance(x, y)
            if d > 2 or x[10:] != y[10:] or x[:8] != y[:8]:
                raise ValueError("Empirical exception")
            observations.append(dict(source=base.name, key=r["key"], probe=r["probe"], distance=d))
    if set(r["key"] for r in observations) != keys:
        raise ValueError("Missing native support")
    jsonl(out/"truth.jsonl.gz", table)
    jsonl(out/"native.jsonl.gz", observations)
    jsonl(out/"counterexamples.jsonl.gz", (r for r in table if r["distance"] == 2))
    return dict(structures=len(keys), truth=len(table), maximum=max(r["distance"] for r in table),
                observed=len(observations), native_maximum=max(r["distance"] for r in observations))


if __name__ == "__main__":
    command(run, __doc__)
