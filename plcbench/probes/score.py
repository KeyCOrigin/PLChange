"""Replay frozen first-token scores. Requires no torch or model files."""
from collections import Counter, defaultdict
import math

from ..audit.blocks import Block, solve
from ..audit.common import command, digest, grouped, jsonl, metrics, read_rows
from ..audit.exp84a import edge_rule
from ..core.data import ROOT, read
from .cases import SYSTEM
from .local import MODELS, YES_SYSTEM

FIRST = ROOT / "evidence/85-local"


def sign(margin):
    return "risk" if margin > 0 else "preserved" if margin < 0 else "invalid"


def combine(normal, swapped):
    first, second = normal["A"] - normal["B"], swapped["B"] - swapped["A"]
    if not all(math.isfinite(x) for x in (first, second)):
        raise ValueError("Nonfinite margin")
    return dict(forward=sign(first), reverse=sign(second), prediction=sign(first + second),
                margin=(first + second) / 2, letter_bias=(first - second) / 2)


def load_scores(folder, name):
    plan = folder / "plan"
    for key, expected in read(plan / "digests.json").items():
        if digest(plan / key) != expected:
            raise ValueError("Plan changed")
    instruction = read(plan / "summary.json")["system"]
    info = read(folder / name / "run.json")
    if (info["source"] != digest(plan / "prompts.jsonl.gz") or
            (info["name"], info["revision"]) != MODELS[name] or instruction not in (SYSTEM, YES_SYSTEM) or info["system"] != instruction):
        raise ValueError("Model or prompt batch changed")
    results = read_rows(folder / name / "scores.jsonl.gz")
    if instruction == YES_SYSTEM:
        results = [dict(key=r["key"], A=r["Yes"], B=r["No"]) for r in results]
    indexed = {r["key"]: r for r in results}
    prompts = {r["key"] for r in read_rows(plan / "prompts.jsonl.gz")}
    if set(indexed) != prompts or len(results) != len(indexed):
        raise ValueError("Duplicate, missing or unexpected output")
    answers = defaultdict(dict)
    for t in read_rows(plan / "assignments.jsonl.gz"):
        row = answers[t["id"], t["view"]]
        if t["flip"] in row:
            raise ValueError("Duplicate answer order")
        row[t["flip"]] = indexed[t["prompt"]]
    return {key: combine(r[False], r[True]) for key, r in answers.items()}


def truth(row):
    ref = solve(row)
    block = Block.from_row(row)
    pred, first = edge_rule(block, ref["before"])
    if (pred["rule"], first) != (ref["label"], ref["earliest"]):
        raise ValueError("Rule and oracle disagree")
    if block.replay(ref["before"], ref["after"], ref["witness"]) != first:
        raise ValueError("Invalid witness")
    return ref


def summarize(items):
    stats = {field: metrics((r["label"], r[field]) for r in items)
             for field in ("prediction", "forward", "reverse")}
    stats["flips"] = sum(r["forward"] != r["reverse"] for r in items)
    stats["robust"] = sum(r["forward"] == r["reverse"] == r["label"] for r in items)
    stats["always_A"] = sum(r["forward"] == "risk" and r["reverse"] == "preserved" for r in items)
    stats["always_B"] = sum(r["forward"] == "preserved" and r["reverse"] == "risk" for r in items)
    stats["ties"] = sum(r["prediction"] == "invalid" for r in items)
    pair_stats = defaultdict(Counter)
    for pair, (a, b) in grouped([r for r in items if r["pair"]], lambda r: r["pair"]).items():
        opposite = a["label"] != b["label"]
        for group in (a["kind"], "opposite" if opposite else "same"):
            c = pair_stats[group]
            c["n"] += 1
            c["both"] += int(all(q["prediction"] == q["label"] for q in (a, b)))
            c["both_robust"] += int(all(q["forward"] == q["reverse"] == q["label"] for q in (a, b)))
            c["different"] += int(a["prediction"] != b["prediction"])
            if opposite:
                gap = (a["margin"] - b["margin"]) * (1 if a["label"] == "risk" else -1)
                c["rank_correct"] += int(gap > 0)
                c["rank_tie"] += int(gap == 0)
    stats["pairs"] = dict(pair_stats)
    return stats


def compare(rows, first, second):
    a, b = ({r["id"]: r for r in rows if r["view"] == k} for k in (first, second))
    if a.keys() != b.keys():
        raise ValueError("Cannot compare different cases")
    result = Counter()
    for key, x in a.items():
        y = b[key]
        hit = x["prediction"] == x["label"], y["prediction"] == y["label"]
        result[{(True, True): "right", (False, False): "wrong",
                (True, False): "lost", (False, True): "gained"}[hit]] += 1
    return dict(result)


def evaluate(folder, out, views):
    items = read_rows(folder / "plan/cases.jsonl.gz")
    cases = {r["id"]: r for r in items}
    gold = {r["id"]: truth(r) for r in items}
    jsonl(out / "truth.jsonl.gz", (dict(id=k, **v) for k, v in gold.items()))
    summary = {}
    for model in MODELS:
        results = load_scores(folder, model)
        if set(results) != {(k, v) for k in cases for v in views}:
            raise ValueError("Incomplete experiment")
        rows = []
        for (key, view), scores in results.items():
            x = cases[key]
            rows.append(dict(id=key, split=x["split"], pair=x["pair"], kind=x["kind"],
                             view=view, block=x["block"], label=gold[key]["label"], **scores))
        for subset, group in grouped(rows, lambda r: r["split"]).items():
            jsonl(out / f"{model}-{subset}.jsonl.gz", group)
            jsonl(out / f"{model}-{subset}-errors.jsonl.gz", (r for r in group
                  if r["prediction"] != r["label"] or r["forward"] != r["reverse"]))
            summary[f"{model}/{subset}"] = dict(
                views={k: summarize(v) for k, v in grouped(group, lambda r: r["view"]).items()},
                change={f"{views[0]}->{k}": compare(group, views[0], k) for k in views[1:]})
    return summary


def run(out):
    return evaluate(FIRST, out, "HTS")


if __name__ == "__main__":
    command(run, __doc__)
