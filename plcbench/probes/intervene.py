"""Exp88. Fresh factorial input interventions at a known scan boundary."""
from itertools import product
from random import Random

from ..audit.common import archive, command, read_rows
from ..core.data import ROOT, dump
from .cases import identity, semantics, uid
from .freeze import freeze
from .local import BIT_SYSTEM

SEED = 880319
BASE = ROOT / "evidence/88-bit"


def cases():
    previous = [r for r in archive("data/micro") if r["policy"] == "drop_outer"]
    previous += read_rows(ROOT / "evidence/84b-order/inputs.jsonl.gz")
    previous += read_rows(ROOT / "evidence/85-local/plan/cases.jsonl.gz")
    used = {identity(row) for row in previous}
    seen_prefixes = set()
    rng = Random(SEED)
    data = []
    for name, pv, n, repeat in product(("CTU", "CTD"), (2, 7, 13), (4, 16, 64), range(2)):
        for _ in range(500):
            prefix = tuple(rng.randrange(4) for _ in range(n))
            if prefix in seen_prefixes:
                continue
            group = uid([name, pv, prefix])
            rows = []
            for x, extra in [(i, []) for i in range(4)] + [(repeat, [0]), (repeat, [1])]:
                row = dict(block=name, PV=pv, prefix=[*prefix, x, 3, *extra],
                           policy="drop_outer", outer=1)
                rows.append(dict(row, id=identity(row), group=group, x=x, n=n, delayed=bool(extra)))
            keys = {r["id"] for r in rows}
            if len(keys) == 6 and keys.isdisjoint(used):
                data.extend(rows)
                seen_prefixes.add(prefix)
                used.update(keys)
                break
        else:
            raise ValueError("Unable to freeze distinct cases")
    return sorted(data, key=lambda r: r["id"])


def render(r, view):
    seq = r["prefix"]
    if view == "D":
        return (f"{semantics(r)}\nComplete input history: {dump(seq)}.\nCopy the state. "
                "In the copy only, set h=0 now. Can Q ever differ between them at a scan end "
                "for some identical future input sequence? Reply 1 for yes or 0 for no.")
    if r["delayed"]:
        raise ValueError("No historical bit is required for the delayed control")
    if view == "B":
        return ("Each scan is an integer from 0 to 3. Its low bit is 1 for 1 or 3, and 0 for 0 or 2. "
                f"Sequence: {dump(seq)}. What is the low bit of the SECOND TO LAST integer?")
    if view == "X":
        return f"Bit sequence: {dump([k & 1 for k in seq])}. What is the SECOND TO LAST bit?"
    if view == "I":
        return ("The low bit is 1 for 1 or 3, and 0 for 0 or 2. "
                f"What is the low bit of {seq[-2]}?")
    raise ValueError(view)


def prepare(out):
    data = cases()
    texts, index = {}, []
    for r in data:
        for v in ("D" if r["delayed"] else "DBXI"):
            text = render(r, v)
            k = uid(text)
            if texts.setdefault(k, text) != text:
                raise ValueError("Prompt collision")
            index.append(dict(id=r["id"], view=v, prompt=k))
    return freeze(out, data, [dict(key=k, text=t) for k, t in sorted(texts.items())], index,
                  system=BIT_SYSTEM, seed=SEED)


if __name__ == "__main__":
    command(prepare, __doc__)
