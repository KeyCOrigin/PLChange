"""Factorial ablation on the sixteen post-hoc all-Q failures from Exp113b."""
import argparse
from collections import Counter
import sys

from ..core.data import ROOT, write
from ..networks.study import compiled, expand, HOLDOUT, traces
from ..verification.synthesize import synthesize, separates
from ..verification.campaign import solve, responses, audit
from ..verification.retest import clocks
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp113 import BLIND

BASE = ROOT/"evidence/117-synthesis"


def subjects():
    check_native(BLIND/"result")
    nets = expand(HOLDOUT)[2]
    rows = read_rows(BLIND/"result/policies.jsonl.gz")
    return {r["key"]: nets[r["key"]] for r in rows if r["views"]["both"]["status"] == "unresolved"}


def prepare(out):
    results = [dict(key=k, **synthesize(net)) for k, net in subjects().items()]
    jsonl(out/"search.jsonl.gz", results)
    return dict(subjects=len(results), trials=sum(sum(r["counts"]) for r in results),
                rejected=sum(len(r["rejected"]) for r in results),
                dominated=sum(len(r["dominated"]) for r in results),
                checked=sum(len(r["tested"]) for r in results),
                selected=sum(len(r["selected"]) for r in results))


def actions():
    check_native(BASE/"plan")
    return {r["key"]: r["selected"] for r in read_rows(BASE/"plan/search.jsonl.gz")}


def native(out):
    bank = actions()
    def jobs(k, net):
        for job in bank[k]:
            for j, ts in enumerate(clocks(job["times"])):
                yield dict(job, probe=job["probe"]+"/"+str(j), times=ts)
    rows, info = compiled(subjects(), jobs)
    jsonl(out/"runs.jsonl.gz", rows)
    write(out/"build.json", info)
    return dict(traces=len(rows))


def run(out):
    check_native(BASE/"capture")
    bank = actions()
    rows = read_rows(BASE/"capture/runs.jsonl.gz")
    lookup = {(r["key"], r["probe"]): r["paths"] for r in rows}
    results = []
    for k, net in subjects().items():
        levels = [{} for _ in range(4)]
        width = len(net["blocks"])
        for job in bank[k]:
            paths = []
            for i, ts in enumerate(clocks(job["times"])):
                native_paths = lookup.pop((k, job["probe"]+"/"+str(i)))
                if traces(net, dict(job, times=ts)) != native_paths:
                    raise ValueError("Runtime disagreement")
                paths.append(native_paths)
            if separates(paths, width) != job["separates"]:
                raise ValueError("Invalid separation")
            for mode in range(4):
                if mode & job["mode"] == job["mode"]:
                    levels[mode][job["probe"]] = responses(paths, width, sink=False)
        plans = []
        for level in levels:
            policy = solve(level, width)
            audit(policy, level, width)
            plans.append(policy)
        results.append(dict(key=k, policies=plans))
    if lookup:
        raise ValueError("Unused native case")
    jsonl(out/"policies.jsonl.gz", results)
    jsonl(out/"remaining.jsonl.gz", (r for r in results if r["policies"][3]["status"]=="unresolved"))
    return {name: dict(Counter(str(r["policies"][mode].get("rounds", "none")) for r in results))
            for mode, name in enumerate(("legacy", "words", "periods", "combined"))}


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(prepare if opts.plan else native if opts.native else run, __doc__)
