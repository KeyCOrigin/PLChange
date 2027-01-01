"""Fault-aware CLI regression on alternative histories and all one-read error locations."""
from collections import Counter

from ..native.sensors import tasks
from ..verification.observe import inspect
from ..verification.sensors import read_field
from .common import command, grouped, jsonl


def measurements():
    yield "none", 0, 0, ()
    yield "trusted", 1, 0, ()
    yield "trusted_bad", 1, 0, (0,)
    for n in (1, 2, 3):
        yield f"n{n}_clean", n, 1, ()
        for i in range(n):
            yield f"n{n}_one_flip", n, 1, (i,)
        if n > 1:
            yield f"n{n}_common", n, 1, tuple(range(n))


def trials():
    for task, q, examples in tasks():
        base = {k: task[k] for k in ("block", "PV", "outer", "policy", "prefix")}
        result = inspect(dict(base, q=q))
        options = result["trusted_options"]
        if len(options) != 1 or len(options[0]) != 1:
            raise ValueError("Unexpected sensing options")
        field = options[0][0]
        for label, item in examples.items():
            bit = read_field(item["state"], task["PV"], field)
            for mode, n, budget, errors in measurements():
                reads = [[field, bit ^ (i in errors)] for i in range(n)]
                request = dict(base, q=q, reads=reads, max_faults=budget)
                outcome = inspect(request)
                answer = outcome["answer"]
                category = "correct" if answer == label else "wrong" if answer in ("risk", "preserved") else answer
                yield dict(id=task["id"], mode=mode, label=label, errors=errors, in_budget=len(errors) <= budget,
                           request=request, answer=answer, category=category, remaining=outcome["remaining"])


def run(out):
    rows = list(trials())
    failures = [r for r in rows if r["category"] != "correct"]
    jsonl(out / "trials.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", failures)
    return dict(n=len(rows), unsafe=sum(r["category"] == "wrong" and r["in_budget"] for r in rows),
                by_mode={k: dict(Counter(r["category"] for r in rs))
                         for k, rs in grouped(rows, lambda r: r["mode"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
