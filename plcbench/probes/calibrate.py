"""Exp89: test whether constant predictions mask transferable score differences."""
from statistics import mean

from ..audit.common import command, grouped, jsonl, read_rows
from .bit_score import readout
from .intervene import BASE
from .local import MODELS


def decide(score, threshold):
    return None if score == threshold else int(score > threshold)


def fit(training):
    levels = sorted({r["score"] for r in training})
    candidates = [0, levels[0] - 1, levels[-1] + 1]
    candidates.extend((a + b) / 2 for a, b in zip(levels, levels[1:]))

    def rank(t):
        correct = sum(decide(r["score"], t) == r["target"] for r in training)
        return -correct, abs(t), t

    return min(candidates, key=rank)


def contrast(group):
    rows = sorted(group, key=lambda r: r["x"])
    if [r["x"] for r in rows] != [0, 1, 2, 3] or len({r["n"] for r in rows}) != 1:
        raise ValueError("Expected all four interventions on the same prefix")
    a, b, c, d = (r["score"] for r in rows)
    return dict(group=rows[0]["group"], n=rows[0]["n"], scores=[a, b, c, d],
                low=[b - a, d - c], high=[c - a, d - b],
                separable=min(b, d) > max(a, c), reversed=min(a, c) > max(b, d),
                all_correct=all(r["prediction"] == r["target"] for r in rows))


def summary(rows, contrasts):
    effects = [gap for g in contrasts for gap in g["low"]]
    nuisances = [abs(gap) for g in contrasts for gap in g["high"]]
    return dict(n=len(rows), groups=len(contrasts), distinct_prompts=len({r["key"] for r in rows}),
                zero_correct=sum(r["zero"] == r["target"] for r in rows),
                correct=sum(r["prediction"] == r["target"] for r in rows),
                ties=sum(r["prediction"] is None for r in rows),
                all_correct=sum(g["all_correct"] for g in contrasts),
                separable=sum(g["separable"] for g in contrasts),
                reversed=sum(g["reversed"] for g in contrasts),
                low_rises=sum(x > 0 for x in effects), low_ties=effects.count(0),
                low_falls=sum(x < 0 for x in effects), low_mean_abs=mean(map(abs, effects)),
                high_changes=sum(x > 0 for x in nuisances), high_mean_abs=mean(nuisances))


def calibrate(data):
    folds, predictions, groups = {}, [], []
    for n, test in grouped(data, lambda r: r["n"]).items():
        train = [r for r in data if r["n"] != n]
        if {r["key"] for r in train} & {r["key"] for r in test}:
            raise ValueError("Identical prompt crossed the length split")
        threshold = fit(train)
        rows = [dict(r, threshold=threshold, prediction=decide(r["score"], threshold)) for r in test]
        contrasts = [contrast(group) for group in grouped(rows, lambda r: r["group"]).values()]
        folds[n] = dict(threshold=threshold, train=len(train), **summary(rows, contrasts))
        predictions.extend(rows)
        groups.extend(contrasts)
    return predictions, groups, dict(overall=summary(predictions, groups), by_length=folds)


def inputs(model):
    raw = readout(model)
    truth = {r["id"]: r for r in read_rows(BASE / f"result/{model}.jsonl.gz") if not r["delayed"]}
    keys = {(r["id"], r["view"]): r["prompt"] for r in read_rows(BASE / "plan/assignments.jsonl.gz")}
    delta = {r["key"]: r["1"] - r["0"] for r in read_rows(BASE / model / "scores.jsonl.gz")}
    for row in read_rows(BASE / "plan/cases.jsonl.gz"):
        if row["delayed"]:
            continue
        rid = row["id"]
        target = row["x"] & 1
        if truth[rid]["label"] != ("risk" if target else "preserved"):
            raise ValueError("Bit and risk differ on this case")
        for view in "DBX":
            key = keys[rid, view]
            score = delta[key]
            zero = decide(score, 0)
            if zero != raw[rid][view] or zero != truth[rid]["bits"][view]:
                raise ValueError("Zero threshold did not reproduce Exp88")
            yield dict(id=rid, group=row["group"], n=row["n"], x=row["x"], view=view,
                       key=key, score=score, zero=zero, target=target)


def run(out):
    report = {}
    for model in MODELS:
        results, details = [], []
        report[model] = {}
        for view, data in grouped(inputs(model), lambda r: r["view"]).items():
            rows, contrasts, stats = calibrate(data)
            report[model][view] = stats
            results.extend(rows)
            details.extend(dict(view=view, **g) for g in contrasts)
        jsonl(out / f"{model}.jsonl.gz", results)
        jsonl(out / f"{model}-groups.jsonl.gz", details)
        jsonl(out / f"{model}-errors.jsonl.gz", (r for r in results if r["prediction"] != r["target"]))
    return report


if __name__ == "__main__":
    command(run, __doc__)
