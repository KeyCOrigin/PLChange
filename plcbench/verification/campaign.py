"""Exact active retest policy with adversarial clock choices and bounded binary read errors."""
from functools import lru_cache
from itertools import combinations


def responses(paths, width, sink=True, errors=1):
    """Each stage's possible records. No pairing of clock choices across hypotheses."""
    if errors not in (0, 1) or width not in (2, 3) or not paths:
        raise ValueError("Unsupported observation model")
    bits = 1 if sink else width
    mask = (1 << bits)-1
    shift = width-1 if sink else 0
    values = [set() for _ in range(width)]
    for record in paths:
        if len(record) != width+1:
            raise ValueError("Missing stage")
        for stage, raw in enumerate(record[1:]):
            if len(raw) != 16 or any(int(c) >= (1 << width) for c in raw):
                raise ValueError("Expected sixteen bounded scans")
            code = sum(((int(c) >> shift) & mask) << (bits*i) for i, c in enumerate(raw[8:]))
            values[stage].add(code)
    if errors:
        return [{n ^ bit for n in words for bit in [0]+[1 << j for j in range(8*bits)]}
                for words in values]
    return values


def candidates(options, value):
    return sum(1 << i for i, possible in enumerate(options) if value in possible)


def response_sets(table, width):
    masks = {}
    for name, options in table.items():
        if len(options) != width or any(not values for values in options):
            raise ValueError("Empty hypothesis support")
        groups = {}
        for j, values in enumerate(options):
            for v in values:
                groups[v] = groups.get(v, 0) | (1 << j)
        masks[name] = sorted(set(groups.values()))
    return masks


def solve(table, width):
    """Select tests by worst-case remaining count, or exhibit indistinguishable responses."""
    if width not in (2, 3):
        raise ValueError("Only two or three reset candidates")
    masks = response_sets(table, width)
    full = (1 << width)-1
    edges = [(1 << i) | (1 << j) for i, j in combinations(range(width), 2)]
    cover = {k: sum(1 << p for p, pair in enumerate(edges) if not any(
                  pair & m == pair for m in groups)) for k, groups in masks.items()}
    needed = (1 << len(edges))-1
    union, prefix = 0, None
    for i, sep in enumerate(cover.values(), 1):
        union |= sep
        if union == needed:
            prefix = i
            break
    if union != needed:
        pair = next(pair for j, pair in enumerate(edges) if not union & (1 << j))
        a, b = [j for j in range(width) if pair & (1 << j)]
        shared = {k: min(values[a] & values[b]) for k, values in table.items()}
        return dict(status="unresolved", pair=[a, b], common=shared)
    # Find the smallest precommitted test set by DP over pairs still needing separation.
    best = {0: []}
    for k, separated in cover.items():
        for seen, tests in list(best.items()):
            after = seen | separated
            if after not in best or len(tests)+1 < len(best[after]):
                best[after] = tests+[k]

    @lru_cache(None)
    def choose(s):
        if s.bit_count() == 1:
            return dict(stage=s.bit_length()-1, rounds=0)
        winner = None
        for name, groups in masks.items():
            branches = sorted({s & group for group in groups if s & group})
            if s in branches:
                continue
            children = {str(b): choose(b) for b in branches}
            cost = 1+max(t["rounds"] for t in children.values())
            if winner is None or cost < winner["rounds"]:
                winner = dict(test=name, rounds=cost, branches=children)
            if cost == 1:
                break
        return winner

    tree = choose(full)
    return dict(status="planned", rounds=tree["rounds"], fixed=best[needed], prefix=prefix, tree=tree)


def audit(policy, table, width):
    """Exercise every permitted next response, including errors, on every compatible branch."""
    if policy["status"] == "unresolved":
        i, j = policy["pair"]
        if set(policy["common"]) != set(table) or any(v not in table[k][i] or v not in table[k][j]
                                                     for k, v in policy["common"].items()):
            raise ValueError("Invalid common-response witness")
        return 0
    for a, b in combinations(range(width), 2):
        if not any(table[k][a].isdisjoint(table[k][b]) for k in policy["fixed"]):
            raise ValueError("Fixed tests incomplete")

    def visit(node, possible):
        if "stage" in node:
            if possible != {node["stage"]} or node["rounds"] != 0:
                raise ValueError("Incorrect assertion")
            return 0
        values = table[node["test"]]
        by_answer = {}
        for i in possible:
            for v in values[i]:
                by_answer.setdefault(v, set()).add(i)
        branches = {str(sum(1 << i for i in group)): group for group in by_answer.values()}
        if set(branches) != set(node["branches"]):
            raise ValueError("Missing response")
        if 1+max(n["rounds"] for n in node["branches"].values()) != node["rounds"]:
            raise ValueError("Incorrect worst-case bound")
        return len(by_answer)+sum(visit(node["branches"][b], g) for b, g in branches.items())

    return visit(policy["tree"], set(range(width)))


def step(policy, table, width, observed):
    """Return next intervention or a bounded hypothesis; refuse out-of-support data."""
    if policy["status"] == "unresolved":
        return policy
    possible, node = (1 << width)-1, policy["tree"]
    for k, value in observed:
        if k != node.get("test") or type(value) is not int:
            raise ValueError("Off-policy response")
        possible &= candidates(table[k], value)
        if not possible:
            return dict(status="inconsistent")
        node = node["branches"][str(possible)]
    if "stage" in node:
        return dict(status="identified", stage=node["stage"])
    return dict(status="request", test=node["test"], remaining=node["rounds"],
                candidates=[j for j in range(width) if possible & (1 << j)])
