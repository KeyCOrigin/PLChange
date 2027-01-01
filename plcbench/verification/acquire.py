"""Minimize extra internal readings or per-campaign repeats under explicit error budgets."""
from itertools import combinations, product
from functools import lru_cache


def differences(paths, width):
    """Bits 0..7 are the sink; later bytes are individual internal output channels."""
    def signature(path):
        order = [width-1, *range(width-1)]
        return sum(((int(v) >> stage) & 1) << (8*b+j)
                   for b, stage in enumerate(order) for j, v in enumerate(path[8:]))
    if width not in (2, 3) or not paths:
        raise ValueError("Bad campaign dimensions")
    codes = [{signature(trace[i+1]) for trace in paths} for i in range(width)]
    return [{x^y for x, y in product(a, b)} for a, b in combinations(codes, 2)]


def requirements(edges, errors=1):
    need = {}
    for edge in edges:
        for d in edge:
            missing = 2*errors+1 - (d & 255).bit_count()
            mask = d >> 8
            if missing > mask.bit_count():
                return None
            if missing > 0:
                need[mask] = max(missing, need.get(mask, 0))
    return tuple(sorted(need.items()))


def minimum_bits(constraints):
    """Exact multicover. Any solution must choose at least d bits in the active pivot."""
    if constraints is None:
        return None

    @lru_cache(None)
    def search(rest):
        if not rest:
            return 0
        mask, d = min(rest, key=lambda r: (r[0].bit_count()-r[1], r[0].bit_count()))
        choices = [1 << i for i in range(mask.bit_length()) if mask & (1 << i)]
        best = None
        for bits in combinations(choices, d):
            picked = sum(bits)
            remaining = tuple((m & ~picked, deficit) for m, n in rest
                              if (deficit := n-(picked & m).bit_count()) > 0)
            if best is not None and d + max((n for m, n in remaining), default=0) >= best.bit_count():
                continue
            more = search(remaining)
            if more is None:
                continue
            full = picked | more
            if best is None or (full.bit_count(), full) < (best.bit_count(), best):
                best = full
        return best
    return search(constraints)


def fields(mask):
    return [f"q{i//8}@{8+i%8}" for i in range(mask.bit_length()) if mask & (1 << i)]


def verify_bits(paths, width, mask):
    """Enumerate received records, independently of the distance constraints."""
    seen = {}
    for stage in range(width):
        for path in {r[stage+1][8:] for r in paths}:
            bits = [(int(v) >> (width-1)) & 1 for v in path]
            bits.extend((int(path[i%8]) >> (i//8)) & 1 for i in range(8*(width-1)) if mask & (1 << i))
            code = sum(bit << i for i, bit in enumerate(bits))
            for error in [0]+[1 << i for i in range(len(bits))]:
                if seen.setdefault(code ^ error, stage) != stage:
                    return False
    return True


def cheapest(tests, width):
    """tests maps ordered job identifiers to lists of admissible raw execution paths."""
    rows = []
    for key, paths in tests.items():
        edges = differences(paths, width)
        constraints = requirements(edges)
        mask = minimum_bits(constraints)
        first = sum(1 << (8*k) for k in range(width-1))
        rows.append(dict(test=key, selected=mask, extra=None if mask is None else fields(mask),
                         first=all(((d & 255).bit_count() + ((d >> 8) & first).bit_count()) >= 3
                                   for edge in edges for d in edge),
                         demands=None if constraints is None else list(constraints)))
    choices = [r for r in rows if r["selected"] is not None]
    best = min(choices, key=lambda r: len(r["extra"]), default=None)
    return best, rows
