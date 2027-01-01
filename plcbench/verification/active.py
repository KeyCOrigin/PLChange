"""Exact worst-case identification using finite, deterministic measurements."""
from functools import lru_cache
from itertools import combinations


class Limit(Exception):
    pass


def follow(tree, values):
    """Traverse a certificate or pause on the next unread field."""
    cost, asked = 0, []
    while "read" in tree:
        name = tree["read"]
        if name not in values:
            return dict(status="request", read=name, cost=cost, asked=asked)
        value = str(values[name])
        if value not in tree["branches"]:
            return dict(status="inconsistent", cost=cost, asked=asked)
        asked.append(name)
        cost += tree["price"]
        tree = tree["branches"][value]
    return dict(status="identified", label=tree["label"], asked=asked, cost=cost)


def plan(labels, columns, costs=None, *, limit=100000, greedy=False):
    """Rows are hypotheses. Each action predicts one observation for each row.

    Equal predictions with different labels are an impossibility certificate.
    Deduplication by partition is valid for deterministic reads, not resampling.
    """
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected a positive node budget")
    costs = {} if costs is None else costs
    if not set(costs) <= set(columns):
        raise ValueError("Unknown measurement cost")
    prices = {k: costs.get(k, 1) for k in columns}
    if any(type(v) is not int or v <= 0 for v in prices.values()):
        raise ValueError("Expected positive integer costs")
    if any(not isinstance(k, str) or not k or len(v) != len(labels) for k, v in columns.items()):
        raise ValueError("Malformed column")
    if not labels:
        return dict(status="inconsistent")
    # Collapse duplicate hypotheses after checking that their labels agree.
    keys = sorted(columns, key=lambda k: (prices[k], k))
    kept = {}
    for i, label in enumerate(labels):
        sig = tuple(str(columns[k][i]) for k in keys)
        j = kept.setdefault(sig, i)
        if label != labels[j]:
            return dict(status="unresolved", reason="indistinguishable", witness=[j, i])
    ids = tuple(kept.values())
    nodes = 0

    def spend():
        nonlocal nodes
        nodes += 1
        if nodes > limit:
            raise Limit

    def splits(rows):
        distinct = set()
        for k in keys:
            by_value = {}
            for i in rows:
                by_value.setdefault(str(columns[k][i]), []).append(i)
            groups = {v: tuple(g) for v, g in by_value.items()}
            partition = tuple(groups.values())
            if len(groups) > 1 and partition not in distinct:
                distinct.add(partition)
                yield k, groups

    @lru_cache(None)
    def solve(rows):
        spend()
        if all(labels[i] == labels[rows[0]] for i in rows):
            return 0, dict(label=labels[rows[0]])
        choices = list(splits(rows))
        if greedy:
            choices = [min(choices, key=lambda z: (max(map(len, z[1].values())), prices[z[0]], z[0]))]
        best = None
        for k, branches in choices:
            price = prices[k]
            if best and price >= best[0]:
                continue
            worst, sub = 0, {}
            for value, branch in branches.items():
                cost, tree = solve(branch)
                worst = max(worst, cost)
                sub[value] = tree
            if best is None or price+worst < best[0]:
                best = price+worst, dict(read=k, price=price, branches=sub)
        return best

    def fixed():
        # The columns chosen in advance must cover every opposite-label pair.
        edges = [(a, b) for a, b in combinations(ids, 2) if labels[a] != labels[b]]
        masks, choices = {}, [[] for _ in edges]
        for k, _ in splits(ids):
            mask = 0
            for i, (a, b) in enumerate(edges):
                if str(columns[k][a]) != str(columns[k][b]):
                    mask |= 1 << i
                    choices[i].append(k)
            masks[k] = mask
        order = sorted(range(len(edges)), key=lambda i: len(choices[i]))

        @lru_cache(None)
        def cover(todo):
            spend()
            if not todo:
                return 0, ()
            pivot = next(i for i in order if todo & (1 << i))
            best = None
            for k in choices[pivot]:
                if best and prices[k] >= best[0]:
                    continue
                sub_cost, fields = cover(todo & ~masks[k])
                value = prices[k]+sub_cost
                if best is None or value < best[0]:
                    best = value, (k, *fields)
            return best

        return cover((1 << len(edges))-1)

    try:
        # Keep the bitset search bounded even on large imported tables.
        if len(ids) > 384 or len(keys) > 2048:
            raise Limit
        cost, tree = solve(ids)
        result = dict(status="planned", cost=cost, tree=tree, exact=not greedy)
        if not greedy:
            total, fields = fixed()
            result.update(fixed_cost=total, fixed_fields=list(fields))
        return dict(result, nodes=nodes)
    except (Limit, RecursionError):
        return dict(status="unresolved", reason="budget", nodes=nodes)
