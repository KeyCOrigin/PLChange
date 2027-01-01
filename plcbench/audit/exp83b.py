"""Exp83b. Targeted changes to length, terminal inputs and capacity on the same folds."""
from fractions import Fraction
from statistics import mean

from ..core.data import ROOT
from .common import archive, command, grouped, jsonl, metrics, read_rows, scores, transition
from .shallow import BASE, BLOCKS, FEATURES, features, fold, holdout

DEPTHS = (1, 2, 4, 6, 10, 16)
BASIC = {k: FEATURES[k] for k in "BCD"}
VARIANTS = {
    **BASIC,
    "L": BASE + ("last",),
    "RC": BASE + ("ratio",),
    "SC": BASE + ("offset",),
    "RD": BASE + ("ratio", "last"),
    "SD": BASE + ("offset", "last"),
    "P": FEATURES["D"] + ("previous",),
    "H": FEATURES["D"] + ("previous_bit", "last_bit"),
}
CONTRASTS = ("B/C", "B/L", "C/D", "C/RC", "C/SC", "D/RD", "D/SD", "D/P", "D/H")


def scale(row):
    if "PV" in row:
        return max(1, 2 * row["PV"])
    step = row["scan_ms"]
    return max(1, (row["pt_ms"] + step - 1) // step)


def encode(row, names):
    prefix = row["prefix"]
    extra = dict(ratio=Fraction(len(prefix), scale(row)), offset=len(prefix) - scale(row),
                 previous=prefix[-2] if len(prefix) > 1 else -1,
                 previous_bit=(prefix[-2] & 1) if len(prefix) > 1 else -1,
                 last_bit=prefix[-1] & 1)
    base = iter(features(row, [k for k in names if k not in extra]))
    return tuple(extra[k] if k in extra else next(base) for k in names)


def ranges(data):
    result = {}
    for block, subset in grouped(data, lambda r: r["block"]).items():
        groups = grouped(subset, fold)
        for key in groups:
            result[block, key] = max(len(r["prefix"]) for r in subset if fold(r) != key)
    return result


def report(rows):
    return dict(scores=scores(rows), changes={c: transition(rows, *c.split("/")) for c in CONTRASTS})


def folds(rows):
    return grouped(rows, lambda r: r["block"] + "/" + r["fold"])


def macro(rows):
    parts = [scores(subset) for subset in folds(rows).values()]
    return {k: mean(v[k]["accuracy"] for v in parts) for k in parts[0]}


def run(out):
    data = [r for r in archive("data/micro") if r["block"] in BLOCKS]
    labels = {r["id"]: r["label"] for r in archive("gold/labels")}
    reference = {r["id"]: r for r in read_rows(ROOT / "evidence/83-audit/micro.jsonl.gz")}
    limits = ranges(data)
    predictions = holdout(data, labels, VARIANTS, encode=encode)
    rows = []
    for x in data:
        key = x["id"]
        raw = predictions[key]
        if any(raw[m] != reference[key]["pred"][m] for m in BASIC):
            raise ValueError(f"Baseline drift for {key}")
        train_max = limits[x["block"], fold(x)]
        rows.append(dict(id=key, block=x["block"], fold=fold(x), label=labels[key],
                         policy=x["policy"], length=len(x["prefix"]), train_max=train_max,
                         span=scale(x), region="above" if len(x["prefix"]) > train_max else "within",
                         earliest=reference[key]["earliest"], pred=raw))

    capacity, checks = {}, []
    for depth in DEPTHS:
        pred = holdout(data, labels, BASIC, depth=depth)
        batch = [dict(r, pred=pred[r["id"]]) for r in rows]
        checks.extend(dict(id=r["id"], depth=depth, pred=r["pred"]) for r in batch)
        capacity[depth] = dict(scores=scores(batch), macro=macro(batch),
                               by_range={k: scores(rs) for k, rs in grouped(batch, lambda r: r["region"]).items()})
    jsonl(out / "depth.jsonl.gz", checks)
    jsonl(out / "rows.jsonl.gz", rows)
    jsonl(out / "folds.jsonl.gz", (dict(fold=k, **report(rs)) for k, rs in folds(rows).items()))
    jsonl(out / "failures.jsonl.gz",
          (dict(id=r["id"], wrong=[k for k, p in r["pred"].items() if p != r["label"]],
                label=r["label"], region=r["region"])
           for r in rows if any(p != r["label"] for p in r["pred"].values())))
    return dict(overall=report(rows), macro=macro(rows), capacity=capacity,
                by_range={k: report(rs) for k, rs in grouped(rows, lambda r: r["region"]).items()},
                by_block={k: scores(rs) for k, rs in grouped(rows, lambda r: r["block"]).items()},
                by_policy={k: scores(rs) for k, rs in grouped(rows, lambda r: r["policy"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
