"""Fixed schedules for a single bad sink bit across a repeatable campaign."""
from collections import deque
from itertools import combinations

from .acquire import differences


def distances(paths, width):
    return tuple(min(3, min((v & 255).bit_count() for v in edge)) for edge in differences(paths, width))


def shortest(table):
    """Each coordinate is the remaining distance needed to separate one pair of stages."""
    dims = len(next(iter(table.values())))
    goal = (0,)*dims
    start = (3,)*dims
    pending = deque([(start, [])])
    seen = {start}
    while pending:
        state, seq = pending.popleft()
        for name, bonus in table.items():
            child = tuple(max(0, x-y) for x, y in zip(state, bonus, strict=True))
            if child == goal:
                return seq+[name]
            if child not in seen:
                pending.append((child, seq+[name]))
                seen.add(child)
    return None


def compare(table):
    return {k: tuple(3*int(x >= 3) for x in d) for k, d in table.items()}


def collision(table, seq, support, width):
    """Find a reading consistent with two labels under one error per trial."""
    for i, (a, b) in enumerate(combinations(range(width), 2)):
        if all(table[k][i] < 3 for k in seq):
            common = []
            for k in seq:
                match = support[k][a] & support[k][b]
                if not match:
                    raise ValueError("Missing collision under per-trial budget")
                common.append(min(match))
            return dict(stages=[a, b], reports=common)
    return None


def decode(seq, supports, words, errors=1):
    """A different allowed clock can realize each report, but the same stage is reset."""
    if len(seq) != len(words) or any(type(w) is not int or not 0 <= w < 256 for w in words):
        raise ValueError("Expected one eight-bit sink word per test")
    if type(errors) is not int or errors < 0:
        raise ValueError("Invalid error allowance")
    return [s for s in range(len(supports[seq[0]]))
            if sum(min((v^w).bit_count() for v in supports[k][s])
                   for w, k in zip(words, seq)) <= errors]
