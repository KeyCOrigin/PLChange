"""Matched counter histories. All construction choices are independent of predictions."""
from itertools import product

from ..core.data import dump, sha
from .blocks import Block
from .exp84a import edge_rule

PV = (3, 6, 7, 8, 9, 12, 16, 24, 32, 48, 64, 96, 127, 128)
TAILS = (2, 8, 32, 128)
WINDOWS = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512)


def segment(pv, pulses):
    """Load/reset low, then exactly pv ones and pv-1 zeroes with a chosen run count."""
    if not 1 <= pulses <= pv:
        raise ValueError("Pulse count outside the construction")
    return [2] + [0] * (pv - pulses) + [1, 0] * (pulses - 1) + [1] * (pv - pulses + 1)


def signature(seq):
    rises = sum(x == 1 and y != 1 for y, x in zip([0] + seq, seq))
    return (len(seq), seq[0], *seq[-2:], seq.count(0), seq.count(1), seq.count(2), rises)


def orders():
    for name, pv, tail in product(("CTU", "CTD"), PV, TAILS):
        for gap in sorted({1, pv // 2, pv - 1}):
            for kind in ("opposite", "both_preserved"):
                yield name, pv, tail, kind, pv, pv - gap
        yield name, pv, tail, "both_risk", 1, pv - 1


def generate():
    seen = set()
    for name, pv, tail, kind, k1, k2 in orders():
        one, two = segment(pv, k1), segment(pv, k2)
        end = [1] * tail + ([0] if kind == "both_preserved" else [])
        prefixes = (one + two + end, two + one + end)
        if signature(prefixes[0]) != signature(prefixes[1]):
            raise ValueError("Matched surface features drifted")
        inputs = []
        for prefix in prefixes:
            row = dict(block=name, PV=pv, outer=1, policy="drop_outer", prefix=prefix)
            key = sha(dump(row).encode())[:20]
            if key in seen:
                raise ValueError("Duplicate synthetic input")
            seen.add(key)
            inputs.append(dict(id=key, **row))
        inputs.sort(key=lambda x: x["id"])
        ids = [r["id"] for r in inputs]
        yield dict(pair=sha(dump(ids).encode())[:20], ids=ids, block=name, pv=pv, tail=tail,
                   kind=kind, pulses=sorted([k1, k2])), inputs


def last_epoch(row):
    """Independent count from the most recent low reset/load; only for this construction."""
    seq = row["prefix"]
    if not seq or seq[0] != 2 or not set(seq) <= {0, 1, 2}:
        raise ValueError("Requires low resets and binary pulses")
    start = len(seq) - 1 - seq[::-1].index(2)
    pulses = sum(x == 1 and prev != 1 for prev, x in zip(seq[start:], seq[start + 1:]))
    count = min(pulses, row["PV"])
    cv = count if row["block"] == "CTU" else row["PV"] - count
    last = int(seq[-1] == 1)
    memory = int(last and seq[-2] != 1)
    return start, (cv, memory, last), int(count == row["PV"])


def window_predictions(row):
    """Only the monitor has access to runtime state. Trees get the raw task alone."""
    block = Block.from_row(row)
    prefix = row["prefix"]
    start, independent, q = last_epoch(row)
    raw = block.run(prefix)
    if independent != raw or block.run(prefix[start:]) != raw:
        raise ValueError("Counter trace and direct event count disagree")
    pred, outputs = {}, {}
    windows = [(f"w{n}", prefix[-n:]) for n in WINDOWS]
    for key, seq in windows + [("since_reset", prefix[start:]), ("full", prefix)]:
        # Recreate state from a cold start if earlier history is unavailable.
        state, end_q = block.step(block.run(seq[:-1]), seq[-1])
        rule, _ = edge_rule(block, state)
        pred[key] = rule["rule"]
        outputs[key] = end_q
    if outputs["full"] != q:
        raise ValueError("Independent Q mismatch")
    return pred, outputs, q, len(prefix) - start
