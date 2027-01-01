"""Exact minimum extra internal output bits for a single robust retest."""
from collections import Counter
from itertools import combinations

from ..verification.acquire import cheapest, verify_bits
from .common import command, grouped, jsonl
from .exp97 import check_native
from .exp113 import REG, BLIND, data


def verify(table, width, best, ledger):
    limit = len(best["extra"]) if best else None
    # Exhaustive, independent check of every cheaper subset. Full failure is monotone.
    for action in ledger:
        paths = table[action["test"]]
        if action["selected"] is None:
            if verify_bits(paths, width, (1 << (8*(width-1)))-1):
                raise ValueError("Rejected feasible action")
            continue
        if not verify_bits(paths, width, action["selected"]):
            raise ValueError("Selected bits can be confounded")
        if limit is None:
            raise ValueError("Missing solution")
        for n in range(limit):
            for subset in combinations(range(8*(width-1)), n):
                if verify_bits(paths, width, sum(1 << i for i in subset)):
                    raise ValueError("Found cheaper solution")


def summary(rows):
    return dict(cases=len(rows), first=sum(r["first"] for r in rows),
                additional_bits=dict(Counter("impossible" if not r["best"] else str(len(r["best"]["extra"]))
                                             for r in rows)))


def run(out):
    records, ledgers = [], []
    for source, base in (("previous", REG), ("recent", BLIND)):
        check_native(base/"result")
        for k, net, cases, meta in data(base):
            width = len(net["blocks"])
            table = {name: job["paths"] for name, job in cases.items()}
            best, details = cheapest(table, width)
            verify(table, width, best, details)
            ledgers.append(dict(batch=source, key=k, actions=details))
            records.append(dict(meta, batch=source, key=k, width=width, best=best,
                                first=any(r["first"] for r in details)))
    jsonl(out/"policies.jsonl.gz", records)
    jsonl(out/"certificates.jsonl.gz", ledgers)
    jsonl(out/"failures.jsonl.gz", (r for r in records if r["best"] is None or not r["first"]))
    return {k: summary(v) for k, v in grouped(records, lambda r: r["batch"]).items()}


if __name__ == "__main__":
    command(run, __doc__)
