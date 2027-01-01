"""Choose a smallest sufficient set of binary observations, using only feasible states."""
from itertools import combinations

BITS = ("zero", "at_pv", "m", "h")


def read_field(state, pv, name):
    cv, m, h = state
    return {"zero": int(cv == 0), "at_pv": int(cv == pv), "m": m, "h": h, "CV": cv}[name]


def partition(index, states, policy, fields):
    if index.graph.cfg[0] not in ("CTU", "CTD") or not states:
        raise ValueError("Need a nonempty counter belief")
    buckets = {}
    for state in states:
        value = tuple(read_field(state, index.graph.cfg[2], f) for f in fields)
        _, witness = index.compare(state, policy)
        buckets.setdefault(value, {}).setdefault("risk" if witness else "preserved", state)
    return buckets


def recommend(index, states, policy, bits=BITS):
    """Require every possible reading to resolve the decision, without seeing the reading."""
    failures, best = [], []
    for size in range(len(bits) + 1):
        for names in combinations(bits, size):
            parts = partition(index, states, policy, names)
            conflict = next(((v, d) for v, d in parts.items() if len(d) > 1), None)
            if conflict:
                value, ends = conflict
                failures.append(dict(fields=names, value=value, conflict=ends))
            else:
                best.append(names)
        if best:
            break
    return dict(minimal=best, failures=failures)


def query(index, states, policy, field, value):
    parts = partition(index, states, policy, (field,))
    outcomes = parts.get((value,), {})
    return ("inconsistent" if not outcomes else "unknown" if len(outcomes) > 1
            else next(iter(outcomes)))
