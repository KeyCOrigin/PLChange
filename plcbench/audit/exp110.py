"""Independently replay two-stage retest policies over all admissible clock shifts."""
import argparse
from itertools import product
import sys

from ..core.data import ROOT, write
from ..native.networks import networks, capture
from ..verification.retest import menu, variants, choose, measure, diagnose
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp100 import execute
from .exp108 import BASE as INCIDENTS

BASE = ROOT/"evidence/110-retest"


def subjects():
    check_native(INCIDENTS)
    cases = {r["case"].split("-")[0] for r in read_rows(INCIDENTS/"conflicts.jsonl.gz")}
    return {k: v for k, v in networks()[1].items() if k in cases}


def native(out):
    nets = subjects()
    rows, builds, failed = capture(nets, variants)
    jsonl(out/"runs.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(structures=len(nets), failed=failed, probes=len(rows))


def validate(net, job, time, channels, errors, refs):
    cut, suffix = job["cut"], job["scans"]-job["cut"]
    seen = {}
    sink = channels == "sink"
    for stage in (0, 1):
        for p in refs[:1] if time == "nominal" else refs:
            base = [int(c) >> int(sink) for c in p[1+stage][cut:]]
            observations = [base]
            if errors:
                for i, bit in product(range(suffix), [1] if sink else [1, 2]):
                    changed = base.copy()
                    changed[i] ^= bit
                    observations.append(changed)
            for obs in observations:
                value = "".join(map(str, obs))
                if seen.setdefault(value, stage) != stage:
                    raise ValueError("False separation")
    for value, stage in seen.items():
        answer = diagnose(net, job, value, channels=channels, errors=errors, time=time)
        if answer["stages"] != [stage]:
            raise ValueError("Invalid recovery")
    return len(seen)


def run(out):
    nets = subjects()
    trials = list(execute(nets, BASE/"capture", variants))
    if not all(r["equal"] for r in trials):
        raise ValueError("Native discrepancy")
    refs = grouped(trials, lambda r: (r["key"], r["base"]))
    tables, selected, totals = [], [], {}
    for key, net in sorted(nets.items()):
        def paths(job):
            return [r["paths"] for r in refs[key, job["probe"]]]
        table = [dict(measure(job, paths(job)), key=key) for job in menu(net)]
        tables.extend(table)
        summary = {}
        for time, channels, errors in product(("nominal", "shift"), ("both", "sink"), (0, 1)):
            job = choose(table, time=time, channels=channels, errors=errors)
            size = validate(net, job, time, channels, errors, paths(job)) if job else 0
            tag = f"{time}_{channels}_{errors}"
            summary[tag] = job["probe"] if job else None
            selected.append(dict(key=key, tag=tag, job=job, distinct_answers=size))
        summary["fixed20"] = sum(r["dt"] == 20 and r["scores"]["shift"]["both"] >= 3 for r in table)
        summary["lose_nominal"] = sum(r["scores"]["nominal"]["both"] > 2 >= r["scores"]["shift"]["both"]
                                       for r in table)
        totals[key] = summary
    jsonl(out/"selected.jsonl.gz", selected)
    jsonl(out/"grid.jsonl.gz", tables)
    jsonl(out/"failures.jsonl.gz", (r for r in tables if r["scores"]["shift"]["both"] <= 2))
    return dict(tests=len(tables), traces=len(trials), chosen=totals,
                no_plan=sum(r["job"] is None for r in selected))


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
