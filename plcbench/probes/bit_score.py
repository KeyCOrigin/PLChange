"""Replay the prospective bit intervention, including the deterministic verifier."""
from collections import Counter, defaultdict
from functools import lru_cache
import math

from ..audit.blocks import Block, solve
from ..audit.common import command, digest, grouped, jsonl, metrics, read_rows
from ..core.data import read
from ..verification.state import StateAnalysis
from .intervene import BASE
from .local import BIT_SYSTEM, MODELS


@lru_cache(None)
def required(block, word):
    engine = StateAnalysis(block, ("CV", "m", "h"), ("drop_outer",))
    return engine.analyze("paired", "drop_outer", word)["minimal"]


def through_tool(block, bit):
    if bit is None:
        return "invalid"
    state, _ = block.step((0, 0, bit), 3)
    witness = block.witness(state, block.migrate(state, "drop_outer"))
    return "risk" if witness else "preserved"


def bit_margins(name, base=BASE):
    plan = base / "plan"
    meta = read(base / name / "run.json")
    for key, expected in read(plan / "digests.json").items():
        if digest(plan / key) != expected:
            raise ValueError("Intervention plan drift")
    if ((meta["name"], meta["revision"]) != MODELS[name] or meta["system"] != BIT_SYSTEM
            or meta["source"] != digest(plan / "prompts.jsonl.gz")):
        raise ValueError("Wrong snapshot or plan")
    raw = read_rows(base / name / "scores.jsonl.gz")
    deltas = {r["key"]: r["1"] - r["0"] for r in raw}
    if (len(deltas) != len(raw) or not all(math.isfinite(x) for x in deltas.values())
            or set(deltas) != {r["key"] for r in read_rows(plan / "prompts.jsonl.gz")}):
        raise ValueError("Incomplete or invalid scores")
    return deltas


def readout(name, base=BASE):
    plan = base / "plan"
    deltas = bit_margins(name, base)
    answers = defaultdict(dict)
    for r in read_rows(plan / "assignments.jsonl.gz"):
        margin = deltas[r["prompt"]]
        if r["view"] in answers[r["id"]]:
            raise ValueError("Use distinct keys for repeated views")
        answers[r["id"]][r["view"]] = int(margin > 0) if margin else None
    return answers


def evaluate(row, answers):
    b = Block.from_row(row)
    proof = solve(row)
    delayed = row["delayed"]
    expected = "D" if delayed else "DBXI"
    word = tuple(row["prefix"][-2:] if delayed else [3])
    fields = required(b, word)
    if fields != ([()] if delayed else [("h",)]):
        raise ValueError("State requirement changed")
    if set(answers) != set(expected):
        raise ValueError("Missing intervention")
    pred = {"D": {0: "preserved", 1: "risk", None: "invalid"}[answers["D"]]}
    if not delayed:
        pred.update({v: through_tool(b, answers[v]) for v in "BXI"})
        pred["discard"] = through_tool(b, 0)
        pred["retain"] = through_tool(b, row["prefix"][-2] & 1)
    else:
        pred["retain"] = solve(dict(row, prefix=word))["label"]
    if pred["retain"] != proof["label"]:
        raise ValueError("Retained state failed")
    return dict(id=row["id"], n=row["n"], block=b.name, group=row["group"], x=row["x"],
                delayed=delayed, required=fields, bits=answers, pred=pred, **proof)


def stats(rows):
    groups = grouped(rows, lambda r: r["group"])
    results = {}
    for method in rows[0]["pred"]:
        scores = metrics((r["label"], r["pred"][method]) for r in rows)
        scores["ties"] = sum(r["pred"][method] == "invalid" for r in rows)
        hits = Counter()
        for group in groups.values():
            group = sorted(group, key=lambda r: r["x"])
            y = [r["pred"][method] for r in group]
            ok = [r["label"] == p for r, p in zip(group, y)]
            hits["groups"] += 1
            hits["all_correct"] += int(all(ok))
            if len(group) == 4:
                if [r["x"] for r in group] != [0, 1, 2, 3]:
                    raise ValueError("Invalid order of interventions")
                for a, b in ((0, 1), (2, 3)):
                    hits["low_pairs_correct"] += int(ok[a] and ok[b])
                    hits["changes_on_low"] += int("invalid" not in (y[a], y[b]) and y[a] != y[b])
                for a, b in ((0, 2), (1, 3)):
                    hits["changes_on_high"] += int("invalid" not in (y[a], y[b]) and y[a] != y[b])
        results[method] = dict(scores, **hits)
    return results


def run(out):
    tasks = read_rows(BASE / "plan/cases.jsonl.gz")
    summary = {}
    for model in MODELS:
        answers = readout(model)
        rows = [evaluate(r, answers[r["id"]]) for r in tasks]
        jsonl(out / f"{model}.jsonl.gz", rows)
        jsonl(out / f"{model}-errors.jsonl.gz", (dict(id=r["id"], label=r["label"], wrong=bad)
              for r in rows if (bad := [m for m, y in r["pred"].items() if y != r["label"]])))
        immediate, delayed = ([r for r in rows if r["delayed"] == flag] for flag in (False, True))
        summary[model] = dict(immediate=stats(immediate), delayed=stats(delayed),
                              by_length={k: stats(rs) for k, rs in grouped(immediate, lambda r: r["n"]).items()},
                              by_x={x: {m: sum(r["label"] == r["pred"][m] for r in rs) for m in "DBXI"}
                                    for x, rs in grouped(immediate, lambda r: r["x"]).items()})
    return summary


if __name__ == "__main__":
    command(run, __doc__)
