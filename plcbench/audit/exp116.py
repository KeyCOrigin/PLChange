"""Stress the difference between global and per-retest read error budgets."""
from collections import Counter
from itertools import combinations, combinations_with_replacement, product

from ..verification.repeats import shortest, compare, distances, collision, decode
from ..verification.campaign import responses
from .common import command, grouped, jsonl
from .exp97 import check_native
from .exp113 import REG, BLIND, data


def verify(seq, table, supports, width):
    # Independent per-action distances from actual error-free native observed words.
    rows = {k: tuple(min(3, min((a^b).bit_count() for a, b in product(x, y)))
                     for x, y in combinations(v, 2)) for k, v in supports.items()}
    if rows != table:
        raise ValueError("Native distance disagreement")
    if seq is None:
        if not any(max(v)==0 for v in zip(*rows.values())):
            raise ValueError("No indistinguishable pair")
        return
    if any(sum(x) < 3 for x in zip(*(rows[k] for k in seq))):
        raise ValueError("Uncertified schedule")
    for subset in combinations_with_replacement(sorted(set(rows.values())), len(seq)-1):
        if subset and all(sum(x) >= 3 for x in zip(*subset)):
            raise ValueError("Not minimal")
    for stage in range(width):
        for word in product(*(supports[k][stage] for k in seq)):
            for pos in range(-1, 8*len(seq)):
                receipt = list(word)
                if pos >= 0:
                    receipt[pos//8] ^= 1 << (pos%8)
                if decode(seq, supports, receipt) != [stage]:
                    raise ValueError("Ambiguous received bits")


def analyze(net, jobs):
    width = len(net["blocks"])
    table = {k: distances(v["paths"], width) for k, v in jobs.items()}
    nominal = {k: distances(v["paths"][:1], width) for k, v in jobs.items()}
    exact = {k: responses(v["paths"], width, errors=0) for k, v in jobs.items()}
    noisy = {k: responses(v["paths"], width) for k, v in jobs.items()}
    seq = shortest(table)
    verify(seq, table, exact, width)
    return dict(table=table, schedule=seq, nominal=shortest(nominal), per_trial=shortest(compare(table)),
                same=min((shortest({k: d}) for k, d in table.items() if min(d)), key=len, default=None),
                collision=collision(table, seq, noisy, width) if seq else None)


def run(out):
    results = []
    for batch, base in (("previous", REG), ("recent", BLIND)):
        check_native(base/"result")
        for k, net, cases, meta in data(base):
            results.append(dict(meta, batch=batch, key=k, **analyze(net, cases)))
    jsonl(out/"schedules.jsonl.gz", results)
    jsonl(out/"impossible.jsonl.gz", (r for r in results if not r["schedule"]))
    jsonl(out/"budget_failures.jsonl.gz", (r for r in results if r["collision"]))
    return {b: dict(instances=len(rows), break_budget=sum(bool(r["collision"]) for r in rows),
                    **{k: dict(Counter(str(len(r[k])) if r[k] else "none" for r in rows))
                       for k in ("schedule", "per_trial", "nominal", "same")})
            for b, rows in grouped(results, lambda r: r["batch"]).items()}


if __name__ == "__main__":
    command(run, __doc__)
