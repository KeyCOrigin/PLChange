"""Verify state projections on the v1 finite profile, without fitting any labels."""
from itertools import combinations
from collections import Counter

from ..verification.state import StateAnalysis
from .blocks import Block
from .common import archive, command, jsonl
from .exp84a import GRID


def profiles():
    for pv in GRID:
        for k in ("CTU", "CTD"):
            yield Block(k, pv=pv, outer=1), ("CV", "m", "h"), (
                "full", "cv_only", "reset_counter", "drop_outer", "drop_both_edges")
    timers = {(r["block"], r["pt_ms"], r["scan_ms"]) for r in archive("data/micro")
              if r["block"] in ("TON", "TOF")}
    for k, pt, scan in sorted(timers):
        yield Block(k, pt_ms=pt, scan_ms=scan), ("ticks",), ("reset",)
    for k in ("RS", "SR"):
        yield Block(k), ("latch", "unused1", "unused2"), ("reset",)


def crosscheck(analysis):
    """Use product-state BFS on every state pair, independently of partition refinement."""
    n = 0
    m = analysis.machine
    for a, b in combinations(analysis.full, 2):
        path = m.witness(a, b)
        if (analysis.full[a] != analysis.full[b]) != bool(path):
            raise ValueError("Full equivalence mismatch")
        if (analysis.first[a] != analysis.first[b]) != (len(path) == 1):
            raise ValueError("One-scan equivalence mismatch")
        n += 1
    return n


def queries(engine):
    yield "now", engine.analyze("current")
    yield "future", engine.analyze("future")
    yield "future_one", engine.analyze("future", single=True)
    for policy in engine.policies:
        yield policy, engine.analyze("paired", policy)
        yield policy + "_one", engine.analyze("paired", policy, single=True)
    if "drop_outer" in engine.policies:
        for signal in (2, 3):
            yield f"after_{signal}", engine.analyze("paired", "drop_outer", (signal,))
        yield "normal_3", engine.analyze("future", known=(3,))
        for u in engine.machine.alphabet:
            yield f"after_3_{u}", engine.analyze("paired", "drop_outer", (3, u))


def run(out):
    runs, rows, conflicts = [], [], []
    verified = total = 0
    counts = Counter()
    for b, fields, policies in profiles():
        engine = StateAnalysis(b, fields, policies)
        key = f"{b.name}-{b.pv}-{b.pt_ms}-{b.scan_ms}"
        if len(engine.full) <= 40:
            verified += crosscheck(engine)
            total += 1
        runs.append(dict(profile=key, fields=fields, normal_states=len(engine.histories),
                         closure=len(engine.full), rounds=engine.sizes))
        by_target = {}
        for name, result in queries(engine):
            examples = result.pop("failures")
            for example in examples:
                conflicts.append(dict(profile=key, query=name, **example))
            rows.append(dict(profile=key, query=name, rejected_masks=len(examples), **result))
            by_target[name] = result
        if b.outer and b.pv:
            for query in ("now", "future", "drop_outer", "after_2", "after_3", "normal_3"):
                masks = by_target[query]["minimal"]
                counts[query + "=" + "|".join(",".join(x) or "empty" for x in masks)] += 1
            for i in b.alphabet:
                counts["delay_one_empty"] += int(by_target[f"after_3_{i}"]["minimal"] == [()])
            counts["horizon_class_loss"] += int(by_target["drop_outer_one"]["classes"]
                                                 < by_target["drop_outer"]["classes"])
    jsonl(out / "profiles.jsonl.gz", runs)
    jsonl(out / "masks.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", conflicts)
    return dict(profiles=len(runs), queries=len(rows), rejected_masks=len(conflicts),
                small_profiles=total, bfs_pairs=verified, positive_pv=dict(counts),
                longest_witness=max(len(c.get("witness", ())) for c in conflicts))


if __name__ == "__main__":
    command(run, __doc__)
