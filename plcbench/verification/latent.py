"""Exact repeated trials under a fixed finite nuisance parameter and adversarial reports."""
from functools import lru_cache
from itertools import combinations

from .campaign import response_sets


def identify(labels, table):
    """Keep a world per (assignment, stage). Stop when the stage alone is unique."""
    n = len(labels)
    if not 1 <= n <= 9:
        raise ValueError("Expected one to nine finite hypotheses")
    masks = response_sets(table, n)
    pairs = [(i, j) for i, j in combinations(range(n), 2) if labels[i] != labels[j]]
    separators = []
    for i, j in pairs:
        choices = [name for name, cols in table.items() if cols[i].isdisjoint(cols[j])]
        if not choices:
            return dict(status="unresolved", pair=[i, j],
                        common={k: min(v[i] & v[j]) for k, v in table.items()})
        separators.append(choices)
    paid = {k: sum(1 << i for i, options in enumerate(separators) if k in options) for k in table}
    order = sorted(range(len(pairs)), key=lambda i: len(separators[i]))

    @lru_cache(None)
    def fixed(todo):
        if todo == 0:
            return ()
        i = next(i for i in order if todo & (1 << i))
        return min(((k, *fixed(todo & ~paid[k])) for k in separators[i]), key=len)

    @lru_cache(None)
    def best(s):
        remaining = {label for i, label in enumerate(labels) if (1 << i) & s}
        if len(remaining) == 1:
            return dict(stage=next(iter(remaining)), rounds=0)
        winner = None
        for key, outcomes in masks.items():
            children = sorted({s & opt for opt in outcomes if s & opt})
            if s in children:
                continue
            branches = {str(child): best(child) for child in children}
            count = 1+max(t["rounds"] for t in branches.values())
            if not winner or count < winner["rounds"]:
                winner = dict(test=key, branches=branches, rounds=count)
            if count == 1:
                break
        return winner

    tree = best((1 << n)-1)
    return dict(status="planned", tree=tree, rounds=tree["rounds"], fixed=list(fixed((1 << len(pairs))-1)))


def replay(labels, table, policy):
    """Recompute the set left by each possible raw observation on each branch."""
    if policy["status"] == "unresolved":
        a, b = policy["pair"]
        if (labels[a] == labels[b] or set(policy["common"]) != set(table)
                or any(x not in table[k][a] or x not in table[k][b] for k, x in policy["common"].items())):
            raise ValueError("No such conflict")
        return 0
    for i, j in combinations(range(len(labels)), 2):
        if labels[i] != labels[j] and not any(table[k][i].isdisjoint(table[k][j]) for k in policy["fixed"]):
            raise ValueError("Incomplete fixed set")

    def visit(worlds, node):
        if "stage" in node:
            if {labels[i] for i in worlds} != {node["stage"]}:
                raise ValueError("Incorrect conclusion")
            return 0
        by_value = {}
        for i in worlds:
            for v in table[node["test"]][i]:
                by_value.setdefault(v, set()).add(i)
        branches = {str(sum(1 << i for i in ws)): ws for ws in by_value.values()}
        if set(branches) != set(node["branches"]):
            raise ValueError("Incomplete observations")
        return len(by_value)+sum(visit(ws, node["branches"][k]) for k, ws in branches.items())
    return visit(range(len(labels)), policy["tree"])
