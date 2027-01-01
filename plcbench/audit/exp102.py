"""Single-scan perturbations and link intervention on previously observed networks."""
import argparse
import sys

from ..core.data import ROOT, write
from ..native.networks import networks, capture
from ..networks.sim import probes, simulate, difference
from .common import command, grouped, jsonl
from .exp100 import execute, stats

BASE = ROOT / "evidence/102-scans"


def variants(net):
    thresholds = sorted({p for _, pt, _ in net["blocks"] for p in (pt, (pt+1)//2) if p})
    old = list(probes(net))
    original = {job["times"][1] for job in old}
    jobs = [dict(j, origin="original") for j in old]
    for dt in thresholds:
        if dt in original:
            continue
        for j in old:
            if j["probe"].startswith("0-"):
                jobs.append(dict(j, origin="added", probe=f't{dt}-{j["probe"]}',
                                 times=[i*dt for i in range(len(j["signals"]))]))
    for job in jobs:
        tag = job["probe"]
        yield dict(job, base=tag, position=None, delta=0)
        for pos in range(1, len(job["times"])):
            for delta in (-1, 1):
                times = job["times"].copy()
                times[pos] += delta
                if all(a < b for a, b in zip(times, times[1:])):
                    yield dict(job, probe=f"{tag}:{pos}:{delta}", times=times,
                               base=tag, position=pos, delta=delta)


def native(out):
    _, nets = networks()
    rows, builds, failed = capture(nets, variants)
    jsonl(out / "runs.jsonl.gz", rows)
    write(out / "build.json", builds)
    return dict(structures=len(nets), failed=failed, probes=len(rows))


def compare(rows):
    base = rows[0]
    if base["delta"] or any(not r["delta"] for r in rows[1:]):
        raise ValueError("Missing or repeated nominal schedule")
    for i in (0, 1):
        initial = base["first"][i]
        changed = [r for r in rows[1:] if r["first"][i] != initial]
        flipped = [r for r in changed if bool(r["first"][i]) != bool(initial)]
        example = (flipped or changed or [None])[0]
        yield dict(origin=base["origin"], key=base["key"], base=base["base"], reset=i+1,
                   initial=initial, variants=len(rows)-1, flip=bool(flipped), shift_only=bool(changed and not flipped),
                   witness=example["probe"] if example else None,
                   after=example["first"][i] if example else initial)


def report(groups):
    return dict(groups=len(groups), flips=sum(g["flip"] for g in groups),
                structures=len({g["key"] for g in groups if g["flip"]}),
                silent_to_active=sum(g["flip"] and not g["initial"] for g in groups),
                active_to_silent=sum(g["flip"] and bool(g["initial"]) for g in groups),
                first_shift_only=sum(g["shift_only"] for g in groups))


def run(out):
    _, nets = networks()
    rows = list(execute(nets, BASE / "capture", variants))
    if set(nets) != {r["key"] for r in rows}:
        raise ValueError("Incomplete coverage")
    for r in rows:
        r["disconnected"] = [simulate(nets[r["key"]], r["signals"], r["times"], r["cut"], m, True)
                             for m in (0, 1)]
        r["transmitted_after_cutting_wire"] = difference(*r["disconnected"], r["cut"])
    groups = grouped(rows, lambda r: (r["key"], r["base"]))
    comparisons = [c for group in groups.values() for c in compare(group)]
    jsonl(out / "results.jsonl.gz", rows)
    jsonl(out / "comparisons.jsonl.gz", comparisons)
    jsonl(out / "sensitive.jsonl.gz", (c for c in comparisons if c["flip"] or c["shift_only"]))
    jsonl(out / "errors.jsonl.gz", (r for r in rows if not r["equal"] or r["transmitted_after_cutting_wire"]))
    by_origin = grouped(comparisons, lambda c: c["origin"])
    return dict(counts=stats(rows), after_cutting_wire=sum(bool(r["transmitted_after_cutting_wire"]) for r in rows),
                nominal=len(groups), total=report(comparisons),
                by_origin={k: report(v) for k, v in by_origin.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
