"""Exp95b: separate trace comparison from transcribing the tool's decision."""
from itertools import product

from ..audit.common import command, grouped, jsonl, read_rows
from ..core.data import ROOT, dump
from .cases import uid
from .collab_score import predictions
from .freeze import freeze
from .local import BIT_SYSTEM, MODELS

BASE = ROOT / "evidence/95b-relay"


def cases():
    for n in (3, 7, 15):
        zero = [0]*n
        early, late = [1] + zero[1:], zero[1:] + [1]
        for a in (zero, early, late, [1]*n, [0]+[1]*(n-1), [1]*(n-1)+[0]):
            yield dict(id=uid([a, a]), a=a, b=a, kind="equal")
        for label, x, y in (("early", zero, early), ("late", zero, late), ("same_count", early, late)):
            for a, b in ((x, y), (y, x)):
                yield dict(id=uid([a, b]), a=a, b=b, kind=label)


def render(row, view, flip):
    a, b = row["a"], row["b"]
    diffs = [x ^ y for x, y in zip(a, b)]
    if view == "W":
        data = f"Original Q: {dump(a)}. Copy Q: {dump(b)}."
    elif view == "P":
        data = f"Q pairs by step [original,copy]: {dump(list(zip(a, b)))}."
    elif view == "D":
        data = f"Q difference by step (1 means different): {dump(diffs)}."
    elif view == "F":
        data = "Tool result: " + ("There is a difference." if any(diffs) else "There is no difference.")
    else:
        raise ValueError(view)
    return (data + "\nDo the two Q outputs differ at any step of the continuation? "
            + ("0 for yes, 1 for no." if flip else "1 for yes, 0 for no."))


def prepare(out):
    data, texts, jobs = list(cases()), {}, []
    for row, mode, flip in product(data, "WPDF", (False, True)):
        msg = render(row, mode, flip)
        k = uid(msg)
        if texts.setdefault(k, msg) != msg:
            raise ValueError("Prompt collision")
        jobs.append(dict(id=row["id"], view=mode, reverse=flip, prompt=k))
    return freeze(out, data, [dict(key=k, text=t) for k, t in sorted(texts.items())], jobs, system=BIT_SYSTEM)


def stats(rows):
    return dict(n=len(rows), prompts=len({k for r in rows for k in r["keys"]}),
                forward=sum(r["p"][0] == r["answer"] for r in rows),
                reverse=sum(r["p"][1] == r["answer"] for r in rows),
                both=sum(r["p"] == [r["answer"]]*2 for r in rows),
                ties=sum(None in r["p"] for r in rows),
                inconsistent=sum(r["p"][0] != r["p"][1] for r in rows))


def run(out):
    tasks = read_rows(BASE / "plan/cases.jsonl.gz")
    report = {}
    for model in MODELS:
        values = predictions(model, BASE)
        rows = []
        for row, view in product(tasks, "WPDF"):
            ps, keys = [], []
            for reverse in (False, True):
                code = values[row["id"], view, reverse]
                ps.append(None if code is None else code ^ reverse)
                keys.append(uid(render(row, view, reverse)))
            rows.append(dict(id=row["id"], kind=row["kind"], view=view, keys=keys, p=ps,
                             answer=int(row["a"] != row["b"])))
        jsonl(out / f"{model}.jsonl.gz", rows)
        jsonl(out / f"{model}-errors.jsonl.gz", (r for r in rows if r["p"] != [r["answer"]]*2))
        report[model] = {m: dict(overall=stats(rs), by_kind={k: stats(ts) for k, ts in
                         grouped(rs, lambda t: t["kind"]).items()})
                         for m, rs in grouped(rows, lambda r: r["view"]).items()}
    return report


if __name__ == "__main__":
    import sys
    planning = "--plan" in sys.argv
    if planning:
        sys.argv.remove("--plan")
    command(prepare if planning else run, __doc__)
