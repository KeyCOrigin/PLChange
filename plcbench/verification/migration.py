"""Test simultaneous switch assignments against histories and all remaining states."""
from collections import deque

from ..core.mapping import migrate, validate
from .logic import Analysis


def compare(engine, patch, prefix, suffix):
    old = ref = frozenset()
    for v in prefix:
        old, ref = engine.old(old, v), engine.new(ref, v)
    left = migrate(old, patch)
    start = dict(old=sorted(old), migrated=sorted(left), reference=sorted(ref))
    for step, v in enumerate(suffix, 1):
        left, ref = engine.new(left, v), engine.new(ref, v)
        changes = {k: [int(k in left), int(k in ref)]
                   for k in engine.outputs if k in left ^ ref}
        if changes:
            return dict(prefix=prefix, suffix=suffix[:step], at_switch=start,
                        first=dict(scan=step, outputs=changes))
    return None


def exhaustive(engine, mapping):
    """Find a residual counterexample or prove closure from every legal switch point."""
    queue, seen = deque(), set()
    for (old, ref), history in engine.starts.items():
        pair = migrate(old, mapping), ref
        if pair not in seen:
            queue.append((pair, history, []))
            seen.add(pair)
    transitions = 0
    while queue:
        (a, b), prefix, path = queue.popleft()
        for v in engine.domain:
            x, y = engine.new(a, v), engine.new(b, v)
            transitions += 1
            if (x ^ y).intersection(engine.outputs):
                counterexample = compare(engine, mapping, prefix, path + [v])
                if counterexample is None:
                    raise ValueError("Verifier could not replay its counterexample")
                return dict(complete=False, checked=transitions, counterexample=counterexample)
            if (x, y) not in seen:
                if len(seen) >= 50000:
                    raise ValueError("State limit reached; do not infer equivalence")
                seen.add((x, y))
                queue.append(((x, y), prefix, path + [v]))
    return dict(complete=True, histories=len(engine.starts), pairs=len(seen), checked=transitions)


class Checker:
    def __init__(self, job, grammar):
        self.job = job
        self.grammar = grammar
        self.engine = Analysis(job)

    def test(self, mapping, regressions):
        validate(self.job, mapping, self.grammar)
        for index, (prefix, suffix) in enumerate(regressions, 1):
            failure = compare(self.engine, mapping, prefix, suffix)
            if failure:
                return dict(status="retest_failed", retested=index, counterexample=failure)
        proof = exhaustive(self.engine, mapping)
        return dict(status="verified" if proof["complete"] else "new_failure",
                    retested=len(regressions), **proof)
