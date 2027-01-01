"""Check exact schedule counts and replay every witness against native exhaustive traces."""
from collections import Counter
from ..core.data import read
from ..native.clocks import CLOCK
from ..native.grid import GRID, experiments, schedules
from ..verification.interval import analyze, trace
from .common import command, digest, grouped, jsonl, read_rows


def check_native(source):
    for k, v in read(source / "digests.json").items():
        if digest(source / k) != v:
            raise ValueError(f"Native observation changed: {k}")


def fixed():
    for r in read_rows(CLOCK / "result/results.jsonl.gz"):
        row = {k: r[k] for k in ("block", "pt_ms", "prefix", "suffix")}
        row.update(gap=[1, max(r["times"])], windows=[[t, t] for t in r["times"]])
        ans = analyze(row)
        example = ans["examples"][str(r["observed"])]
        ok = ans["schedules"] == 1 and [example[k] for k in ("q", "left", "right")] == r["actual"]
        yield dict(id=r["id"], ok=ok, first=example["first"])


def evaluate(r, ts, runs):
    lookup = {tuple(t): trial for t, trial in zip(ts, runs, strict=True)}
    nominal = lookup[tuple(range(0, 21, 4))]
    for t, refs in zip(ts, runs):
        p = trace(r, t)
        if [p[k] for k in ("q", "left", "right", "first")] != refs:
            raise ValueError("Native single-trace mismatch")
    for view in ("missing", "anchored", "interior", "observe", "invalid"):
        row = dict(r)
        if view != "missing":
            row["windows"] = [None]*5 + [[20, 20]]
        if view == "interior":
            row["windows"][2] = [8, 8]
        if view == "observe":
            row["q"] = nominal[0]
        if view == "invalid":
            row["windows"][1] = [2, 2]
        expected = Counter()
        for t, (q, _, _, first) in lookup.items():
            if view != "missing" and t[-1] != 20:
                continue
            if view == "interior" and t[2] != 8:
                continue
            if view == "observe" and q != nominal[0]:
                continue
            if view == "invalid" and t[1] != 2:
                continue
            expected[str(first)] += 1
        ans = analyze(row)
        if ans["first"] != expected:
            raise ValueError("Independent schedule counts differ")
        for item in ans["examples"].values():
            if lookup[tuple(item["times"])] != [item[k] for k in ("q", "left", "right", "first")]:
                raise ValueError("Independent timing witness mismatch")
        yield dict(view=view, request=row, nominal=nominal[3], **ans)


def stats(rows):
    c = Counter(r["verdict"] for r in rows)
    return dict(n=len(rows), decisions=dict(c), max_peak=max(r["peak"] for r in rows),
                nominal_quiet=sum(r["verdict"] == "possible" and r["nominal"] == 0 for r in rows),
                nominal_difference=sum(r["verdict"] == "possible" and r["nominal"] > 0 for r in rows))


def run(out):
    base = GRID / "capture"
    check_native(base)
    check_native(CLOCK / "result")
    old = list(fixed())
    jsonl(out / "regression.jsonl.gz", old)
    ts = read_rows(base / "schedules.jsonl.gz")
    if ts != schedules():
        raise ValueError("Clock grid drift")
    rows = []
    runs = read_rows(base / "runs.jsonl.gz")
    for r, entry in zip(experiments(), runs, strict=True):
        if entry["case"] != r:
            raise ValueError("Grid changed")
        rows.extend(evaluate(r, ts, entry["trials"]))
    jsonl(out / "stress.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", (r for r in rows if r["verdict"] == "possible"))
    return dict(replay=dict(n=len(old), failed=sum(not r["ok"] for r in old)),
                direct=len(runs)*len(ts),
                pressure={k: stats(rs) for k, rs in grouped(rows, lambda r: r["view"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
