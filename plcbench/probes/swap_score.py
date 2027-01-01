"""Score localization under a question reversal with identical bit counts."""
from itertools import product
from statistics import mean

from ..audit.common import command, grouped, jsonl, read_rows
from .bit_score import readout
from .local import MODELS
from .swap_plan import SWAP

VIEWS = ("X", "last")
PLACES = ("first", "penultimate", "last")


def scored(name):
    answers = readout(name, SWAP)
    raw = read_rows(SWAP / name / "scores.jsonl.gz")
    scores = {r["key"]: r["1"] - r["0"] for r in raw}
    keys = {(r["id"], r["view"]): r["prompt"]
            for r in read_rows(SWAP / "plan/assignments.jsonl.gz")}
    for r in read_rows(SWAP / "plan/cases.jsonl.gz"):
        rid, bits = r["id"], r["bits"]
        wrong = [v for v, bit in zip(VIEWS, bits[-2:]) if answers[rid][v] != bit]
        yield dict(r, pred=answers[rid], score={v: scores[keys[rid, v]] for v in VIEWS}, wrong=wrong)


def analyze(rows):
    def bits(r):
        return r["bits"][0], *r["bits"][-2:]

    base = {bits(r): r for r in rows}
    if (len(rows) != 8 or len(base) != 8 or len({tuple(r["bits"][1:-2]) for r in rows}) != 1
            or set(base) != set(product((0, 1), repeat=3))):
        raise ValueError("Incomplete or mismatched intervention")
    result = dict(group=rows[0]["group"], n=rows[0]["n"], pairs=[], controls={})
    for f in (0, 1):
        left, right = base[f, 1, 0], base[f, 0, 1]
        x = left["score"]["X"] - right["score"]["X"]
        last = right["score"]["last"] - left["score"]["last"]
        if x == 0 or last == 0:
            outcome = "tie"
        elif x > 0 and last > 0:
            outcome = "both"
        elif x < 0 and last < 0:
            outcome = "neither"
        else:
            outcome = "one"
        result["pairs"].append(dict(first=f, ids=[left["id"], right["id"]], X=x, last=last,
                                    outcome=outcome, direct=not (left["wrong"] or right["wrong"])))
    for v, target in zip(VIEWS, (1, 2)):
        def margin(key):
            return base[tuple(key)]["score"][v]

        controls = {}
        for place, label in enumerate(PLACES):
            gaps = []
            for key in sorted(base):
                if not key[place]:
                    b = list(key)
                    b[place] = 1
                    gaps.append(margin(b) - margin(key))
            controls[label] = gaps
        swaps = []
        for key in sorted(base):
            if key[0] and not key[target]:
                b = list(key)
                b[0], b[target] = 0, 1
                swaps.append(margin(b) - margin(key))
        result["controls"][v] = dict(controls, swap_first=swaps)
    return result


def describe(values):
    return dict(up=sum(x > 0 for x in values), tie=values.count(0), down=sum(x < 0 for x in values),
                mean_abs=mean(abs(x) for x in values))


def summary(rows, groups):
    pairs = [p for g in groups for p in g["pairs"]]
    result = dict(n=len(rows), groups=len(groups), pair_count=len(pairs),
                  outcomes={k: sum(p["outcome"] == k for p in pairs)
                            for k in ("both", "one", "neither", "tie")},
                  direct_pairs=sum(p["direct"] for p in pairs),
                  pass_groups=sum(all(p["outcome"] == "both" for p in g["pairs"]) for g in groups))
    for v in VIEWS:
        controls = {key: describe([x for g in groups for x in g["controls"][v][key]])
                    for key in (*PLACES, "swap_first")}
        result[v] = dict(correct=sum(v not in r["wrong"] for r in rows),
                         one=sum(r["pred"][v] == 1 for r in rows),
                         ties=sum(r["pred"][v] is None for r in rows),
                         swap_tail=describe([p[v] for p in pairs]), **controls)
    return result


def report(rows, groups):
    overall = summary(rows, groups)
    by_length = {n: summary(rs, [g for g in groups if g["n"] == n])
                 for n, rs in grouped(rows, lambda r: r["n"]).items()}
    if set(by_length) != {8, 32, 96} or any(r["groups"] != 12 for r in by_length.values()):
        raise ValueError("Unexpected split")
    passed = overall["pass_groups"] >= 27 and all(r["pass_groups"] >= 8 for r in by_length.values())
    return dict(overall=overall, by_length=by_length, passed=passed)


def run(out):
    result = {}
    for name in MODELS:
        rows = list(scored(name))
        groups = [analyze(g) for g in grouped(rows, lambda r: r["group"]).values()]
        jsonl(out / f"{name}.jsonl.gz", rows)
        jsonl(out / f"{name}-groups.jsonl.gz", groups)
        jsonl(out / f"{name}-errors.jsonl.gz", (r for r in rows if r["wrong"]))
        jsonl(out / f"{name}-failed-pairs.jsonl.gz", (dict(group=g["group"], **p) for g in groups
              for p in g["pairs"] if p["outcome"] != "both"))
        result[name] = report(rows, groups)
    return result


if __name__ == "__main__":
    command(run, __doc__)
