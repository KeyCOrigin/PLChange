"""Boolean LD parsing and single-scan transitions, without labels or search."""
from functools import lru_cache
import re


def parse(code, inputs, outputs):
    if not isinstance(code, str) or not 1 <= len(code) <= 512:
        raise ValueError("Missing or oversized ladder")
    rows = [r.split() for r in code.split(";")]
    for row in rows:
        if (len(row) < 2 or not re.fullmatch("[A-Z]", row[0])
                or not all(re.fullmatch("[A-Za-z]+", p) for p in row[1:])):
            raise ValueError("Expected coil and nonempty contact paths")
    names = {r[0] for r in rows}
    used = set("".join(p.upper() for _, *paths in rows for p in paths))
    if (len(rows) != len(names) or names.intersection(inputs) or len(names) > 10
            or not names.issuperset(outputs) or used - names - set(inputs)):
        raise ValueError("Check variable declarations, single writes and coil limit")
    return rows, names


def compile_scan(rows, inputs):
    @lru_cache(maxsize=65536)
    def scan(state, value):
        bits = set(state)
        bits.update(k for i, k in enumerate(inputs) if value >> i & 1)
        for coil, *paths in rows:
            on = any(all((ch.upper() in bits) != ch.islower() for ch in p) for p in paths)
            if on:
                bits.add(coil)
            else:
                bits.discard(coil)
        return frozenset(bits.difference(inputs))
    return scan


def equal(a, b):
    """JSON equality preserving the distinction between integers and booleans."""
    import json
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
