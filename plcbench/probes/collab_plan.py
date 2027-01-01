"""Exp95: generate history triples and blinded query assignments before local inference."""
from itertools import product
from random import Random

from ..audit.blocks import Block
from ..audit.common import archive, command, read_rows
from ..core.data import ROOT, dump
from .cases import uid, semantics
from .freeze import freeze
from .local import BIT_SYSTEM

SEED = 950612
BASE = ROOT / "evidence/95-collab"


def tail(rng, count, width, single):
    lows = [0] + [1] * (count-1)
    highs = [1] * (count-1) + [1 if single else 2]
    slots = [(lows, i) for i in range(count)] + [(highs, i) for i in range(count - int(single))]
    for _ in range(width - sum(lows) - sum(highs)):
        values, i = rng.choice(slots)
        values[i] += 1
    return [x for a, b in zip(lows, highs) for x in [0]*a + [1]*b]


def history(b, seq):
    s = b.initial
    rows = []
    for u in seq:
        s, q = b.step(s, u)
        rows.append([*s, q])
    return rows


def cases():
    rng = Random(SEED)
    prior = archive("data/micro")
    for d in ("85-local", "88-bit"):
        prior += read_rows(ROOT / "evidence" / d / "plan/cases.jsonl.gz")
    prior += read_rows(ROOT / "evidence/84b-order/inputs.jsonl.gz")
    used = {(r["block"], r.get("PV"), tuple(r["prefix"])) for r in prior}
    rows = []
    for name, pv, rep in product(("CTU", "CTD"), (3, 6, 9), range(4)):
        b = Block(name, pv=pv, outer=1)
        for _ in range(100):
            level = rng.randrange(1, pv)
            common = [rng.randrange(4) for _ in range(4 + rep)] + [2]
            seqs = [common + tail(rng, k, pv*2 + 3, single)
                    for k, single in ((level, False), (level, True), (pv, False))]
            keys = {(name, pv, tuple(seq)) for seq in seqs}
            if len(keys) == 3 and not keys & used:
                used.update(keys)
                break
        else:
            raise ValueError("Repeated history")
        group = uid([name, pv, seqs])
        word = [1, 0] * (pv-level-1) + [1]
        for i, prefix in enumerate(seqs):
            rows.append(dict(block=name, PV=pv, outer=1, policy="drop_outer", prefix=prefix,
                             id=uid([name, pv, prefix]), group=group, slot=i, word=word,
                             flip=bool(rng.randrange(2))))
    return sorted(rows, key=lambda r: r["id"])


def ask(row, view):
    b = Block.from_row(row)
    prefix, word = row["prefix"], row["word"]
    if view == "W":
        s = b.run(prefix)
        sequences = []
        for start in (s, b.migrate(s, "drop_outer")):
            line = []
            for u in word:
                start, q = b.step(start, u)
                line.append(q)
            sequences.append(line)
        info = f"Original Q: {dump(sequences[0])}. Copy Q: {dump(sequences[1])}."
    else:
        info = f"{semantics(row)}\nPast: {dump(prefix)}."
        if view == "T":
            info += f"\nAfter each past scan [CV,m,h,Q]: {dump(history(b, prefix))}."
        info += f"\nCopy now. Set only h in the copy to 0. Both then receive {dump(word)}."
    return info + "\nDo the two Q outputs differ at any step of the continuation? 1 for yes, 0 for no."


def route(pair, view, reverse):
    a, b = pair
    block = Block.from_row(a)
    items = (b, a) if b["flip"] else (a, b)
    states = [history(block, r["prefix"])[-1] for r in items]
    intro = "Exactly one of two histories occurred. You can read one current bit."
    if view == "R":
        data = f"{semantics(a)}\nPossible histories: {dump([r['prefix'] for r in items])}."
    elif view == "S":
        data = f"Possible final states [CV,m,h,Q]: {dump(states)}."
    elif view == "V":
        data = f"Values across both histories: m={dump([s[1] for s in states])}, Q={dump([s[3] for s in states])}."
    else:
        raise ValueError(view)
    fields = ("Q", "m") if reverse else ("m", "Q")
    return (f"{intro}\n{data}\nWhich bit differs between the histories and identifies the actual one? "
            f"Reply 0 to read {fields[0]} or 1 to read {fields[1]}.")


def pairs(rows):
    lookup = {r["group"]: r for r in rows if r["slot"] == 0}
    return [(lookup[r["group"]], r) for r in rows if r["slot"] != 0]


def prompts(rows):
    mapping, index = {}, []

    def add(key, view, reverse, message):
        token = uid(message)
        if mapping.setdefault(token, message) != message:
            raise ValueError("Prompt collision")
        index.append(dict(id=key, view=view, reverse=reverse, prompt=token))

    for r in rows:
        for view in "HTW":
            add(r["id"], view, False, ask(r, view))
    for a, b in pairs(rows):
        for view, flip in product("RSV", (False, True)):
            add(b["id"], view, flip, route((a, b), view, flip))
    return [dict(key=k, text=v) for k, v in sorted(mapping.items())], index


def prepare(out):
    rows = cases()
    return freeze(out, rows, *prompts(rows), system=BIT_SYSTEM, seed=SEED)


if __name__ == "__main__":
    command(prepare, __doc__)
