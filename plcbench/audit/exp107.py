"""Stress the unknown location of one clock shift and an unreliable output bit."""
from collections import Counter
from itertools import product

from ..core.data import ROOT
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp102 import BASE


def pack(trace):
    if len(trace) != 8 or any(x not in "0123" for x in trace):
        raise ValueError("Expected eight two-bit scans")
    return sum(int(d) << (2*i) for i, d in enumerate(trace))


def bit_flips(words):
    return {n ^ bit for n in words for bit in [0]+[1 << i for i in range(16)]}


def separate(left, right):
    """left and right map word -> one supporting trace."""
    a, b = min(product(left, right), key=lambda pair: (pair[0]^pair[1]).bit_count())
    distance = (a^b).bit_count()
    common = bit_flips(left) & bit_flips(right)
    if bool(common) != (distance <= 2):
        raise ValueError("Error neighborhoods disagree")
    differences = {x^y for x, y in product(left, right)}
    always = 65535
    for d in differences:
        always &= d
    up = [i+8 for i in range(8) if always & (1 << (i*2))]
    down = [i+8 for i in range(8) if always & (2 << (i*2))]
    result = dict(first=8 in up, second=9 in up, both=all(d & 5 for d in differences),
                  one_up=bool(up), one_down=bool(down), all_down=all(d & 0xaaaa for d in differences),
                  all_up=all(d & 0x5555 for d in differences), all_clean=distance > 0, one_error=distance > 2)
    return dict(checks=result, guaranteed_upstream=up, guaranteed_downstream=down,
                distance=distance, witness=[left[a], right[b]],
                shared_with_one_error=min(common) if common else None)


def assess(rs):
    if len(rs) != 31 or rs[0]["delta"]:
        raise ValueError("Incomplete perturbation family")
    result = dict(key=rs[0]["key"], base=rs[0]["base"])
    supports = [{}, {}]
    for r in rs:
        for stage, first in enumerate(r["first"]):
            if first:
                trace = r["paths"][stage+1][r["cut"]:]
                supports[stage].setdefault(pack(trace), dict(probe=r["probe"], first=first, trace=trace))
    n = sum(map(bool, supports))
    result.update(status=("inconsistent", "identified", "unresolved")[n])
    if n == 2:
        result.update(separate(*supports))
    return result


def run(out):
    check_native(BASE/"result")
    previous = ROOT/"evidence/106-queries"
    check_native(previous)
    edge = [r for r in read_rows(previous/"queries.jsonl.gz")
            if "noisy" in r and "q0@8" not in r["noisy"]["singles"]]
    if not all("q0@9" in r["noisy"]["singles"] for r in edge):
        raise ValueError("Pair diagnosis changed")
    rows = read_rows(BASE/"result/results.jsonl.gz")
    records = [assess(rs) for rs in grouped(rows, lambda r: (r["key"], r["base"])).values()]
    pending = [r for r in records if r["status"] == "unresolved"]
    jsonl(out / "groups.jsonl.gz", records)
    jsonl(out / "four_pairs.jsonl.gz", edge)
    jsonl(out / "collisions.jsonl.gz", (r for r in pending if not r["checks"]["one_error"]))
    jsonl(out / "first_failures.jsonl.gz", (r for r in pending if not r["checks"]["first"]))
    return dict(groups=len(records), status=dict(Counter(r["status"] for r in records)),
                previous_exceptions=len(edge), clocks=31,
                minimum_distance=dict(Counter(str(r["distance"]) for r in pending)),
                counts={name: sum(r["checks"][name] for r in pending) for name in pending[0]["checks"]})


if __name__ == "__main__":
    command(run, __doc__)
