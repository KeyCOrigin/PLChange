"""Test one privileged simulator memory bit before or after the first updated scan."""
import argparse
from itertools import combinations, product
import sys

from ..core.data import ROOT, write
from ..networks.native import build_networks
from ..networks.sim import logic
from ..networks.study import traces
from ..verification.synthesize import alphabet
from ..verification.retest import clocks
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp118 import chains

BASE = ROOT/"evidence/118b-memory"
MODES = {"outputs_only": None, "middle_before": 0, "last_before": 1, "middle_after": 2}


def test(net):
    first = net["blocks"][0]
    if first[0] != "ton":
        raise ValueError("Unexpected source")
    v = next(g[0] for g in alphabet(net) if logic(first[2], g[0], [0, 0, 0]))
    dt = first[1]//4+1
    return dict(cut=8, signals=[v]*16, times=[i*dt for i in range(16)])


def native(out):
    nets = chains()
    records = []
    with build_networks(nets, inspect_edges=True) as (execute, meta):
        for k, net in sorted(nets.items()):
            job = test(net)
            for ts in clocks(job["times"]):
                paths = [execute(k, job["signals"], ts, job["cut"], mask) for mask in (0, 1, 2, 4)]
                records.append(dict(job, key=k, times=ts, paths=paths))
    jsonl(out/"measurements.jsonl.gz", records)
    write(out/"build.json", meta)
    return dict(traces=len(records))


def check(paths, cut, expected):
    for i, (trace, bits) in enumerate(paths):
        prev = int(trace[cut-1])
        pre_mid = 0 if i == 2 else prev & 1
        pre_last = 0 if i == 3 else (prev >> 1) & 1
        post_mid = int(trace[cut]) & 1
        if bits != pre_mid + 2*pre_last + 4*post_mid or trace != expected[i]:
            raise ValueError("Memory or trajectory mismatch")


def verify(rows, bit):
    choices = [set() for _ in range(3)]
    for r in rows:
        for stage, (trace, value) in enumerate(r["paths"][1:]):
            q = sum(int(word) << (i*3) for i, word in enumerate(trace[r["cut"]:]))
            if bit is not None:
                q |= ((value >> bit) & 1) << 24
            choices[stage].add(q)
    d = min((a^b).bit_count() for left, right in combinations(choices, 2) for a, b in product(left, right))
    seen, collisions = {}, []
    for j, words in enumerate(choices):
        for w in sorted(words):
            for shift in [-1, *range(24+int(bit is not None))]:
                written = w ^ (0 if shift < 0 else 1 << shift)
                other = seen.setdefault(written, j)
                if other != j:
                    collisions.append(dict(received=written, stages=[other, j]))
    if (d > 2) != (not collisions):
        raise ValueError("Unreliable distance")
    return dict(distance=d, identified=not collisions, distinct_reports=len(seen), conflicts=collisions)


def run(out):
    check_native(BASE/"capture")
    rows = read_rows(BASE/"capture/measurements.jsonl.gz")
    nets = chains()
    groups = grouped(rows, lambda r: r["key"])
    if set(groups) != set(nets):
        raise ValueError("Missing network")
    for key, records in groups.items():
        job = test(nets[key])
        if [r["times"] for r in records] != list(clocks(job["times"])):
            raise ValueError("Missing timing")
        for r in records:
            check(r["paths"], r["cut"], traces(nets[key], r))
    scores = [dict(key=k, mode=name, **verify(rs, bit)) for k, rs in groups.items() for name, bit in MODES.items()]
    jsonl(out/"scores.jsonl.gz", scores)
    jsonl(out/"failures.jsonl.gz", (r for r in scores if not r["identified"]))
    return {k: dict(success=sum(r["identified"] for r in rs), distances=[r["distance"] for r in rs])
            for k, rs in grouped(scores, lambda r: r["mode"]).items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
