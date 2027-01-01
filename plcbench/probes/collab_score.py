"""Score local first-token judgments, evidence acquisition and deterministic filtering separately."""
from collections import Counter

from ..audit.common import command, grouped, jsonl, read_rows
from .bit_score import bit_margins
from .collab_plan import BASE
from .collab_verify import tool, verify
from .local import MODELS


def predictions(name, base=BASE):
    # Check snapshot, bit prompt, source integrity and complete prompt coverage.
    margins = bit_margins(name, base)
    mapping = {}
    for a in read_rows(base / "plan/assignments.jsonl.gz"):
        key = a["id"], a["view"], a["reverse"]
        m = margins[a["prompt"]]
        if key in mapping:
            raise ValueError("Duplicate or invalid decision")
        mapping[key] = None if m == 0 else int(m > 0)
    return mapping


def judgment(rows):
    return dict(n=len(rows), correct=sum(r["hit"] for r in rows),
                ties=sum(r["pred"] is None for r in rows),
                risk=sum(r["answer"] for r in rows),
                detected=sum(r["answer"] and r["hit"] for r in rows),
                false_alarm=sum(r["answer"] == 0 and r["pred"] == 1 for r in rows),
                triples=sum(all(t["hit"] for t in g) for g in grouped(rows, lambda r: r["group"]).values()))


def action(code, reverse):
    if code is None:
        return None
    return ("m", "Q")[code ^ reverse]


def execute(trial, field):
    # The tool sees both candidate predictions but gets just one reading from the actual world.
    worlds = trial["worlds"]
    return [tool(worlds, field, w[field]) if field else None for w in worlds]


def routing(rows):
    c = Counter(n=len(rows))
    for r in rows:
        fields = r["fields"]
        c["both"] += int(fields == [r["expected"]]*2)
        c["disagree"] += int(fields[0] != fields[1])
        c["ties"] += int(None in fields)
        for i, order in enumerate(("forward", "reverse")):
            c[order] += int(fields[i] == r["expected"])
            for y, pred in zip(r["answers"], r["outputs"][i]):
                key = "unresolved" if pred is None else "correct" if pred == y else "wrong"
                c[order + "_" + key] += 1
    return dict(c)


def assess(data, truth, trials, predictions):
    direct, routes = [], []
    for t in data:
        key = t["id"]
        for view in "HTW":
            y = truth[key]["answer"]
            p = predictions[key, view, False]
            direct.append(dict(id=key, view=view, group=t["group"], answer=y, pred=p, hit=p == y))
    for t in trials:
        for view in ("R", "S", "V", "always_m", "always_Q", "compare"):
            if view == "compare":
                left, right = t["worlds"]
                fields = ["m" if left["m"] != right["m"] else "Q"] * 2
            elif view.startswith("always_"):
                fields = [view[-1]] * 2
            else:
                fields = [action(predictions[t["id"], view, flip], flip) for flip in (False, True)]
            routes.append(dict(id=t["id"], group=t["group"], view=view, expected=t["field"], fields=fields,
                               answers=[w["answer"] for w in t["worlds"]], outputs=[execute(t, f) for f in fields]))
    return direct, routes


def run(out):
    data, truth, trials = verify()
    report = {}
    for name in MODELS:
        direct, routes = assess(data, truth, trials, predictions(name))
        jsonl(out / f"{name}-direct.jsonl.gz", direct)
        jsonl(out / f"{name}-routes.jsonl.gz", routes)
        jsonl(out / f"{name}-errors.jsonl.gz", [r for r in direct if not r["hit"]] +
              [r for r in routes if r["fields"] != [r["expected"]]*2])
        report[name] = dict(judge={v: judgment(rs) for v, rs in grouped(direct, lambda r: r["view"]).items()},
                            route={v: routing(rs) for v, rs in grouped(routes, lambda r: r["view"]).items()})
    return report


if __name__ == "__main__":
    command(run, __doc__)
