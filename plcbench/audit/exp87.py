"""Measure the shortest suffix preserving both observable futures from unknown starts."""
from collections import Counter
from functools import lru_cache

from ..core.data import ROOT
from ..verification.history import HistoryIndex
from ..verification.state import StateAnalysis
from .blocks import Block
from .common import archive, command, grouped, jsonl, read_rows

GOALS = ("current", "normal", "one", "paired")


@lru_cache(maxsize=128)
def index_for(block, policy):
    if block.name in ("TON", "TOF"):
        names = ("ticks",)
    elif block.name in ("RS", "SR"):
        names = ("Q", "unused1", "unused2")
    else:
        names = ("CV", "m", "h")
    return HistoryIndex(StateAnalysis(block, names, (policy,)), policy)


def measure(row):
    b = Block.from_row(row)
    history, policy = row["prefix"], row["policy"]
    index = index_for(b, policy)
    by_goal = {g: index.shortest(history, g) for g in GOALS}
    k, fallback, previous = by_goal["paired"]
    proof = index.conflict(history, k, previous)
    # For a cold-start fallback even the *full* observed word is ambiguous without that premise.
    unknown = index.separate(history, index.compose(previous, history[0])) if fallback else None
    full = b.run(history)
    reference = index.engine.full
    original = reference[full], reference[b.migrate(full, policy)]
    outcomes = {}
    for goal, (size, cold, _) in by_goal.items():
        rebuilt = b.run(history[len(history) - size:])
        pair = reference[rebuilt], reference[b.migrate(rebuilt, policy)]
        loss = original != pair
        wrong = (original[0] == original[1]) != (pair[0] == pair[1])
        if loss and goal == "paired":
            raise ValueError(f"Unsafe cut on {row['id']}")
        outcomes[goal] = dict(scans=size, fallback=cold, lost_behavior=loss, wrong_risk=wrong,
                              too_short=size < k or (size == k and fallback and not cold))
        if loss:
            outcomes[goal].update(index.distinguish(full, rebuilt))
    return dict(id=row["id"], block=b.name, policy=policy, length=len(history),
                risk=original[0] != original[1], shorter_conflict=proof,
                unknown_start_conflict=unknown, results=outcomes)


def summary(rows):
    info = dict(n=len(rows), scans=sum(r["length"] for r in rows),
                failures_one_shorter=sum(r["shorter_conflict"] is not None for r in rows))
    for g in GOALS:
        counts = Counter()
        for r in rows:
            item = r["results"][g]
            for name in ("scans", "lost_behavior", "wrong_risk", "too_short", "fallback"):
                counts[name] += int(item[name])
            counts["shortened"] += int(item["scans"] < r["length"])
        info[g] = dict(counts)
    return info


def run(out):
    data = dict(v1=archive("data/micro"),
                order=read_rows(ROOT / "evidence/84b-order/inputs.jsonl.gz"),
                probes=[r for r in read_rows(ROOT / "evidence/85-local/plan/cases.jsonl.gz")
                        if r["split"] == "prospective"])
    report = {}
    for name, inputs in data.items():
        rows = [measure(r) for r in inputs]
        jsonl(out / f"{name}.jsonl.gz", rows)
        jsonl(out / f"{name}-failures.jsonl.gz", (dict(id=r["id"], failed=bad)
              for r in rows if (bad := [g for g in GOALS if r["results"][g]["lost_behavior"]])))
        report[name] = dict(overall=summary(rows),
                            block={k: summary(rs) for k, rs in grouped(rows, lambda r: r["block"]).items()},
                            policy={k: summary(rs) for k, rs in grouped(rows, lambda r: r["policy"]).items()})
    gold = {r["id"]: r["label"] for r in archive("gold/labels")}
    for r in read_rows(out / "v1.jsonl.gz"):
        if r["risk"] != (gold[r["id"]] == "risk"):
            raise ValueError("Unexpected disagreement with archive")
    return report


if __name__ == "__main__":
    command(run, __doc__)
