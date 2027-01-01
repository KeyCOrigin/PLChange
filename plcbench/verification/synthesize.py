"""Expand replay inputs by full Boolean signatures and timer-sensitive scan periods."""
from itertools import product

from ..networks.sim import logic, probes
from ..networks.study import traces
from .acquire import differences
from .retest import clocks


def alphabet(net):
    blocks = net["blocks"]
    partition = {}
    for word in range(1 << net["ports"]):
        vector = tuple(logic(expr, word, q) for _, _, expr in blocks
                       for q in product((0, 1), repeat=len(blocks)))
        partition.setdefault(vector, []).append(word)
    return list(partition.values())


def stimuli(net):
    words = [g[0] for g in alphabet(net)]
    return {tuple(y if a <= i < b else x for i in range(16)) for x, y in product(words, repeat=2)
            for a, b in ((0, 16), (8, 16), (4, 16), (6, 16), (7, 16), (2, 10), (6, 9), (4, 8))}


def actions(net):
    old = list(probes(net))
    words = {tuple(j["signals"]) for j in old}
    periods = {j["times"][1] for j in old}
    expanded = {pt//r+1 for _, pt, _ in net["blocks"] if pt for r in (1, 2, 4, 6)}
    for dt, pattern in product(sorted(periods|expanded), sorted(words|stimuli(net))):
        yield (1 if pattern not in words else 0) | (2 if dt not in periods else 0), dict(
            probe=f"{dt}-"+".".join(map(str, pattern)), times=[dt*i for i in range(16)],
            cut=8, signals=list(pattern))


def separates(paths, width):
    return sum(1 << i for i, diffs in enumerate(differences(paths, width))
               if min(d.bit_count() for d in diffs) >= 3)


def synthesize(net):
    width = len(net["blocks"])
    full = (1 << (width*(width-1)//2))-1
    by_source = [{} for _ in range(4)]
    counts = [0]*4
    rejected, dominated, tested = [], [], []
    for mode, job in actions(net):
        counts[mode] += 1
        selected = by_source[mode]
        if full in selected:
            dominated.append(job["probe"])
            continue
        paths = [traces(net, job)]
        upper = separates(paths, width)
        if not upper:
            rejected.append(job["probe"])
            continue
        if any(upper & m == upper for m in selected):
            dominated.append(job["probe"])
            continue
        paths.extend(traces(net, dict(job, times=ts)) for ts in list(clocks(job["times"]))[1:])
        actual = separates(paths, width)
        tested.append(dict(id=job["probe"], mode=mode, nominal=upper, actual=actual))
        if actual and actual not in selected:
            selected[actual] = dict(job, mode=mode, separates=actual)
    accepted = [job for variants in by_source for job in variants.values()]
    return dict(partition=alphabet(net), counts=counts, rejected=rejected, dominated=dominated,
                tested=tested, selected=accepted)
