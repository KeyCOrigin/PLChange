"""Scan jitter margins, independent-clock false alarms, and search budget stress."""
from collections import Counter
from ..native.clocks import cases
from ..verification.interval import analyze, trace
from .common import command, grouped, jsonl


def request(r, radius, mode):
    times, d = r["times"], r["scan_ms"]
    gap = {"uniform": [d, d], "bounded": [d-1, d+1], "box": [1, 2*d]}[mode]
    windows = [[t, t] if i in (0, len(times)-1) else [t-radius, t+radius] for i, t in enumerate(times)]
    return dict(block=r["block"], prefix=r["prefix"], suffix=r["suffix"], pt_ms=r["pt_ms"],
                windows=windows, gap=gap)


def margins(r, mode):
    stats, first_change, proof = [], None, None
    base = trace(r, r["times"])
    for j in range(4):
        req = request(r, j, mode)
        ans = analyze(req)
        if ans["verdict"] in ("inconsistent", "unresolved") or str(base["first"]) not in ans["first"]:
            raise ValueError("Baseline schedule missing")
        if stats and ans["schedules"] < stats[-1]["schedules"]:
            raise ValueError("Wider window lost a schedule")
        if ans["verdict"] == "possible" and first_change is None:
            first_change, proof = j, ans["examples"]
        stats.append({k: ans[k] for k in ("first", "schedules", "peak", "expanded", "verdict")})
    return dict(group=r["group"], mode=mode, base=base, row=r, threshold=first_change,
                witness=proof, series=stats)


def split_clock(r):
    # A no-change copy must be identical. Use precisely one timestamp displacement on just one side.
    baseline = trace(r, r["times"])
    for i in range(1, len(r["times"])-1):
        for offset in (-1, 1):
            times = r["times"].copy()
            times[i] += offset
            alt = trace(r, times)
            if baseline["left"] != alt["left"]:
                return dict(group=r["group"], base=baseline, alt=alt, pos=i, shift=offset)
    return None


def long_run(n):
    r = dict(block="TON", pt_ms=30, prefix=[1, 1], suffix=[1]*(n-2),
             gap=[9, 11], windows=[[0, 0]]+[[10*i-1, 10*i+1] for i in range(1, n-1)]+[[10*(n-1)]*2])
    complete, small = analyze(r), analyze(r, limit=100)
    return dict(n=n, result=complete, limited=small)


def run(out):
    bases = [r for r in cases() if r["delta"] == 0]
    results = [margins(r, mode) for r in bases for mode in ("uniform", "bounded", "box")]
    false = [f for r in bases if (f := split_clock(r))]
    long = [long_run(n) for n in (64, 256, 512)]
    jsonl(out / "margins.jsonl.gz", results)
    jsonl(out / "split-errors.jsonl.gz", false)
    jsonl(out / "long.jsonl.gz", long)
    paired = grouped(results, lambda r: r["group"])
    changes = []
    for key, items in paired.items():
        by_mode = {r["mode"]: r["threshold"] for r in items}
        if by_mode["bounded"] != by_mode["box"]:
            changes.append(dict(group=key, **by_mode))
    jsonl(out / "gap-errors.jsonl.gz", changes)
    return dict(bases=len(bases), split=len(false), gap_changes=len(changes),
                thresholds={m: dict(Counter(str(r["threshold"]) for r in rs))
                            for m, rs in grouped(results, lambda r: r["mode"]).items()},
                long=[dict(n=r["n"], digits=len(str(r["result"]["schedules"])), peak=r["result"]["peak"],
                           expanded=r["result"]["expanded"], limited=r["limited"]["verdict"]) for r in long])


if __name__ == "__main__":
    command(run, __doc__)
