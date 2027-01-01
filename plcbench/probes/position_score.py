"""Separate effects of the last bit and the bit immediately before it."""
from collections import Counter
from ..audit.common import command, grouped, jsonl, read_rows
from .bit_score import readout
from .local import MODELS
from .position_plan import POSITION, text


def answer(row, mode):
    return row["bits"][-1 if mode == "last" else -2]


def summary(rows):
    result = {}
    for mode in ("X", "trim", "last", "mark"):
        stats = Counter(n=len(rows), unique_inputs=len({tuple(r["bits"]) for r in rows}))
        unique = {}
        for row in rows:
            pred = row["pred"][mode]
            pair = pred, answer(row, mode)
            if unique.setdefault(text(row["bits"], mode), pair) != pair:
                raise ValueError("Inconsistent prediction or target for identical prompt")
            stats["correct"] += int(pred == answer(row, mode))
            stats["one"] += int(pred == 1)
            stats["ties"] += int(pred is None)
        stats["unique_prompts"] = len(unique)
        stats["unique_correct"] = sum(pred == gold for pred, gold in unique.values())
        for g in grouped(rows, lambda r: r["group"]).values():
            by_last = {tuple(r["bits"][-2:]): r["pred"][mode] for r in g}
            if len(by_last) != 4 or len(g) != 4:
                raise ValueError("Missing factorial cell")
            stats["four_correct"] += int(all(answer(r, mode) == r["pred"][mode] for r in g))
            for dim in (0, 1):
                for key in ("target", "final"):
                    a, b = ((by_last[0, dim], by_last[1, dim]) if key == "target"
                            else (by_last[dim, 0], by_last[dim, 1]))
                    stats[key + "_flips"] += int(a is not None and b is not None and a != b)
                    stats[key + "_tracks"] += int((a, b) == (0, 1))
        result[mode] = dict(stats)
    return result


def run(out):
    items = read_rows(POSITION / "plan/cases.jsonl.gz")
    report = {}
    for name in MODELS:
        values = readout(name, POSITION)
        rows = [dict(r, pred=values[r["id"]]) for r in items]
        jsonl(out / f"{name}.jsonl.gz", rows)
        jsonl(out / f"{name}-errors.jsonl.gz", (dict(id=r["id"], wrong=bad) for r in rows
              if (bad := [m for m, p in r["pred"].items() if answer(r, m) != p])))
        report[name] = dict(overall=summary(rows),
                            by_length={n: summary(rs) for n, rs in grouped(rows, lambda r: r["n"]).items()})
    return report


if __name__ == "__main__":
    command(run, __doc__)
