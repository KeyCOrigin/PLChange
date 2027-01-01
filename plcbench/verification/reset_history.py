"""Find how much pre-cut Q history distinguishes two possible resets."""
from itertools import product
import json
import sys

from ..core.data import dump


def minimum(left, right, cut):
    """left and right contain digit strings Q0 + 2*Q1, grouped by reset stage."""
    if not left or not right:
        raise ValueError("Need traces for both resets")
    n = len(left[0])
    if type(cut) is not int or not 0 < cut < n:
        raise ValueError("Bad cut")
    if any(not isinstance(x, str) or len(x) != n or set(x)-set("0123") for xs in (left, right) for x in xs):
        raise ValueError("Invalid traces")

    def bits(x):
        return sum(int(d) << (2*i) for i, d in enumerate(x))

    a, b = [{bits(x): x for x in xs} for xs in (left, right)]
    deltas = {u^v: (a[u], b[v]) for u, v in product(a, b)}
    by_depth = []
    for h in range(cut+1):
        start = 2*(cut-h)
        best = min(deltas, key=lambda d: (d >> start).bit_count())
        by_depth.append(dict(depth=h, distance=(best >> start).bit_count(), witness=deltas[best]))
    result = dict(curve=by_depth)
    for error, name in enumerate(("clean", "one_error")):
        depth = next((r["depth"] for r in by_depth if r["distance"] > 2*error), None)
        single = []
        if depth != 0:
            for i in range(cut-1, -1, -1):
                for k in (0, 1):
                    if all((d >> (2*cut)).bit_count()+((d >> (2*i+k)) & 1) > 2*error for d in deltas):
                        single.append(f"q{k}@{i}")
        result[name] = dict(required_scans=depth, single_extra_bits=single)
    return result


if __name__ == "__main__":
    try:
        print(dump(minimum(**json.load(sys.stdin))))
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        sys.exit(f"Invalid trace: {exc}")
