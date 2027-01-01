"""Exp84a. Check the drop_outer hypothesis against the actual v1 transition system."""
from collections import Counter, deque

from ..core.data import ROOT
from .blocks import Block
from .common import archive, command, grouped, jsonl, read_rows, scores, transition
from .exp83b import VARIANTS, encode
from .shallow import holdout

GRID = (*range(33), 63, 64, 99, 100, 101, 127, 128, 255)
SPECS = {k: VARIANTS[k] for k in "LDPH"}


def edge_rule(block, state):
    """Prediction to be checked, never used to prune the independent BFS."""
    if block.name not in ("CTU", "CTD") or block.outer != 1:
        raise ValueError("Requires outer edge detector on a v1 counter")
    cv, memory, high = state
    distance = block.pv - cv if block.name == "CTU" else cv
    gates = dict(outer=bool(high), inner=not memory, distance=distance > 0)
    pred = {"rule": "risk" if all(gates.values()) else "preserved"}
    for removed in gates:
        active = all(v for key, v in gates.items() if key != removed)
        pred["omit_" + removed] = "risk" if active else "preserved"
    first = 2 * distance - 1 if pred["rule"] == "risk" else 0
    return pred, first


def reachable(block):
    """Each reachable state with one shortest nonempty history, including initial if revisited."""
    queue = deque([(block.initial, ())])
    seen = set()
    while queue:
        state, history = queue.popleft()
        for signal in block.alphabet:
            target, _ = block.step(state, signal)
            if target in seen:
                continue
            seen.add(target)
            path = history + (signal,)
            yield target, path
            if target != block.initial:
                queue.append((target, path))


def exhaustive(grid=GRID):
    for name in ("CTU", "CTD"):
        for pv in grid:
            block = Block(name, pv=pv, outer=1)
            for state, prefix in reachable(block):
                changed = block.migrate(state, "drop_outer")
                witness = block.witness(state, changed)
                pred, first = edge_rule(block, state)
                checked = block.replay(state, changed, witness)
                yield dict(block=name, pv=pv, prefix=prefix, state=state, witness=witness,
                           label="risk" if witness else "preserved", earliest=len(witness),
                           predicted_first=first, replayed=checked, pred=pred)


def regression():
    data = [r for r in archive("data/micro") if r["policy"] == "drop_outer"]
    labels = {r["id"]: r["label"] for r in archive("gold/labels")}
    pooled = {r["id"]: r for r in read_rows(ROOT / "evidence/83b-ablation/rows.jsonl.gz")}
    separate = holdout(data, labels, SPECS, encode=encode)
    for x in data:
        key = x["id"]
        block = Block.from_row(x)
        state = block.run(x["prefix"])
        pred, first = edge_rule(block, state)
        for m in SPECS:
            pred["pooled_" + m] = pooled[key]["pred"][m]
            pred["separate_" + m] = separate[key][m]
        yield dict(id=key, block=block.name, pv=block.pv, state=state, pred=pred,
                   label=labels[key], earliest=pooled[key]["earliest"], predicted_first=first)


def run(out):
    old = list(regression())
    states = list(exhaustive())
    if len(old) != 774:
        raise ValueError("Unexpected v1 cohort")
    jsonl(out / "public.jsonl.gz", old)
    jsonl(out / "states.jsonl.gz", states)
    contradictions, failures = [], []
    for r in old + states:
        if r["pred"]["rule"] != r["label"] or r["predicted_first"] != r["earliest"] or (
                "replayed" in r and r["replayed"] != r["earliest"]):
            contradictions.append(r)
        incorrect = [m for m, p in r["pred"].items() if p != r["label"]]
        if incorrect:
            key = r.get("id", [r["block"], r["pv"], r["state"]])
            failures.append(dict(key=key, label=r["label"], wrong=incorrect))
    jsonl(out / "failures.jsonl.gz", failures)
    if contradictions:
        jsonl(out / "contradictions.jsonl", contradictions)
        raise ValueError("drop_outer rule failed. Inspect contradictions.jsonl")
    return dict(grid=GRID, exhaustive=scores(states), public=scores(old),
                by_block={k: scores(rs) for k, rs in grouped(old, lambda r: r["block"]).items()},
                changes={m: transition(old, "pooled_" + m, "separate_" + m) for m in SPECS},
                public_gate_counts=dict(Counter(str((r["state"][1], r["state"][2],
                                                     r["state"][0] == (r["pv"] if r["block"] == "CTU" else 0)))
                                                for r in old)),
                max_earliest=max(r["earliest"] for r in states), disagreements=len(contradictions))


if __name__ == "__main__":
    command(run, __doc__)
