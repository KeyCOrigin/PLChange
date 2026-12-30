"""One-shot, simultaneous state migration rules and a finite-state regression oracle."""
from collections import deque
from itertools import combinations
import re

from .logic import Analysis, parse


def pins(job):
    names = [parse(job[k], job["I"], job["O"])[1] for k in ("old", "new")]
    if names[0] - names[1]:
        raise ValueError("A rejected update cannot be repaired by a state mapping")
    return sorted(names[0]), sorted(names[1] - set(job["O"]))


def expressions(names, grammar):
    if grammar not in ("literal", "boolean"):
        raise ValueError("Unknown grammar")
    yield from ("0", "1")
    yield from names
    for x in names:
        yield "!" + x
    if grammar == "boolean":
        for op in "&|^":
            for x, y in combinations(names, 2):
                yield x + op + y


def evaluate(expr, state):
    if expr in ("0", "1"):
        return expr == "1"
    if len(expr) == 1 and expr.isupper():
        return expr in state
    if re.fullmatch("![A-Z]", expr):
        return expr[1] not in state
    if re.fullmatch("[A-Z][&|^][A-Z]", expr):
        x, y = expr[0] in state, expr[2] in state
        return {"&": x and y, "|": x or y, "^": x != y}[expr[1]]
    raise ValueError("Unsupported expression")


def validate(job, mapping, grammar="boolean"):
    names, targets = pins(job)
    allowed = set(expressions(names, grammar))
    if not isinstance(mapping, dict) or any(
        k not in targets or not isinstance(expr, str) or expr not in allowed
        for k, expr in mapping.items()
    ):
        raise ValueError("Only known local targets and old state expressions are allowed")


def migrate(state, mapping):
    # Every RHS reads the original snapshot, never a previous assignment.
    return frozenset((state - mapping.keys()) | {k for k, e in mapping.items() if evaluate(e, state)})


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
