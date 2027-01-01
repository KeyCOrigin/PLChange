"""Freeze independent bit sequences for query-dependent, count-preserving swaps."""
from itertools import product
from random import Random

from ..audit.common import command, read_rows
from ..core.data import ROOT
from .cases import uid
from .freeze import freeze
from .local import BIT_SYSTEM
from .position_plan import POSITION, text

SEED = 900317
SWAP = ROOT / "evidence/90-swap"


def cases():
    rng = Random(SEED)
    result = []
    for n in (8, 32, 96):
        seen = set()
        while len(seen) < 12:
            middle = tuple(rng.randrange(2) for _ in range(n))
            if middle in seen:
                continue
            seen.add(middle)
            for first, target, last in product((0, 1), repeat=3):
                bits = [first, *middle, target, last]
                result.append(dict(id=uid(bits), group=uid(middle), bits=bits, n=n))
    return sorted(result, key=lambda r: r["id"])


def prepare(out):
    rows = cases()
    seen = {r["key"] for r in read_rows(POSITION / "plan/prompts.jsonl.gz")}
    prompts, index = [], []
    for r, view in product(rows, ("X", "last")):
        message = text(r["bits"], view)
        key = uid(message)
        if key in seen:
            raise ValueError("Repeated prompt")
        seen.add(key)
        prompts.append(dict(key=key, text=message))
        index.append(dict(id=r["id"], view=view, prompt=key))
    return freeze(out, rows, sorted(prompts, key=lambda r: r["key"]), index,
                  seed=SEED, system=BIT_SYSTEM)


if __name__ == "__main__":
    command(prepare, __doc__)
