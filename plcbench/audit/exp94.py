"""Exhaust all consistent input/output belief pairs and stress stale observations."""
from collections import Counter, deque
from functools import lru_cache

from ..native.graph import BASE, config, load_graphs
from ..verification.uncertain import ObservationIndex
from .common import archive, command, jsonl, read_rows


def closure(index, limit=100000):
    graph = index.graph
    universe = frozenset(index.paths)
    queue = deque([(universe, universe, (), "")])
    seen = {(universe, universe)}
    policies = tuple(graph.cuts[graph.initial])
    counts, examples = Counter(), {}

    @lru_cache(None)
    def signature(states):
        return tuple(frozenset(index.full[s] != index.full[graph.migrate(s, p)] for s in states)
                     for p in policies)

    @lru_cache(None)
    def extend(states, u):
        split = [set(), set()]
        for s in states:
            t, q = graph.step(s, u)
            split[q].add(t)
        return frozenset(split[0]), frozenset(split[1]), frozenset(split[0] | split[1])

    while queue:
        blind, full, word, observed = queue.popleft()
        for u in graph.alphabet:
            a, b = extend(blind, u), extend(full, u)
            for q in (0, 1):
                exact = b[q]
                if not exact:
                    continue
                counts["extensions"] += 1
                if len(exact) > 1:
                    counts["multiple_states"] += 1
                for mode, subset in (("last", a[q]), ("stale", b[2])):
                    if exact == subset:
                        continue
                    if not exact < subset:
                        raise ValueError("Discarding observations excluded a valid end state")
                    counts[mode + "_different"] += 1
                    changes = [p for p, x, y in zip(policies, signature(exact), signature(subset)) if x != y]
                    if changes:
                        counts[mode + "_decision"] += 1
                    key = mode + ("_decision" if changes else "_only_states")
                    if key not in examples:
                        examples[key] = dict(prefix=word + (u,), q=observed + str(q), policies=changes,
                                             extra=min(subset - exact), valid=min(exact))
                nxt = a[2], exact
                if nxt not in seen:
                    if len(seen) >= limit:
                        raise ValueError("Observation closure exceeded limit")
                    queue.append((*nxt, word + (u,), observed + str(q)))
                    seen.add(nxt)
    return dict(cfg=graph.cfg, pairs=len(seen), counts=dict(counts), examples=examples)


def run(out):
    indices = {cfg: ObservationIndex(g) for cfg, g in load_graphs().items()}
    rows = [closure(index) for index in indices.values()]
    jsonl(out / "closure.jsonl.gz", rows)
    traces = {r["id"]: r["q"] for r in read_rows(BASE / "traces.jsonl.gz")}
    invalid, stale, eligible = [], [], 0
    for r in archive("data/micro"):
        prefix, q = r["prefix"], traces[r["id"]]
        index = indices[config(r)]
        exact = index.decide(index.observe(prefix, q), r["policy"])["answer"]
        outdated = index.decide(index.observe(prefix, q[:-1] + "?"), r["policy"])["answer"]
        if exact != outdated:
            stale.append(dict(id=r["id"], q=q, exact=exact, stale=outdated))
        if len(q) >= 2:
            eligible += 1
            corrupt = str(1 - int(q[0])) + q[1:]
            if not index.observe(prefix, corrupt):
                invalid.append(dict(id=r["id"], corrupted=corrupt, actual=q))
    jsonl(out / "impossible.jsonl.gz", invalid)
    jsonl(out / "stale.jsonl.gz", stale)
    counts = sum((Counter(r["counts"]) for r in rows), Counter())
    return dict(configs=len(rows), pairs=sum(r["pairs"] for r in rows), counts=dict(counts),
                modified=eligible, inconsistent=len(invalid), stale_v1=len(stale))


if __name__ == "__main__":
    command(run, __doc__)
