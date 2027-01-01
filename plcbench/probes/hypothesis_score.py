"""Score local proposals and deterministic controls on all admissible pulses."""
import argparse
from math import comb
import sys

from ..audit.common import command, digest, grouped, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp100 import execute, stats
from ..core.data import ROOT, read, write
from ..native.networks import networks, capture
from .hypotheses import BASE, FIELDS, RULE, SYSTEM, replay, universe
from .local import MODELS


def native(out):
    _, nets = networks()
    rows, builds, failed = capture(nets, universe)
    jsonl(out / "runs.jsonl.gz", rows)
    write(out / "build.json", builds)
    return dict(structures=len(nets), failed=failed, probes=len(rows))


def load_scores(base, name, system=SYSTEM, fields=FIELDS):
    model_id, rev = MODELS[name]
    info = read(base / name / "run.json")
    previous = read(ROOT / "evidence/95-collab" / name / "run.json")
    prompts = base / "plan/prompts.jsonl.gz"
    if ((info["name"], info["revision"], info["system"]) != (model_id, rev, system)
            or info["source"] != digest(prompts) or info["artifacts"] != previous["artifacts"]):
        raise ValueError("Snapshot or prompt mismatch")
    results = {}
    for r in read_rows(base / name / "scores.jsonl.gz"):
        if r["key"] in results or replay(r["steps"], fields) != r["proposals"]:
            raise ValueError("Inconsistent proposal")
        results[r["key"]] = r["proposals"]
    if set(results) != {r["key"] for r in read_rows(prompts)}:
        raise ValueError("Prompt coverage")
    return results


def proposals():
    check_native(BASE / "plan")
    predictions = {name: load_scores(BASE, name) for name in MODELS}
    for p in read_rows(BASE / "plan/pairs.jsonl.gz"):
        yield p["key"], "rule", RULE
        for name, results in predictions.items():
            for mode in ("full", "masked"):
                yield p["key"], f"{name}_{mode}", results[p[mode]]


def random_hit(n_hit, budget, exact):
    size = 640 * len(FIELDS[-1])
    winners = n_hit if exact else n_hit*len(FIELDS[-1])
    return 1-comb(size-winners, budget)/comb(size, budget)


def physical(row):
    return tuple(row["signals"]), row["times"][1]


def evaluate(key, method, codes, lookup):
    seen = set()
    for rank, code in enumerate(codes, 1):
        row = lookup[key, code[:4]]
        observed = row["first"][0]
        yield dict(key=key, method=method, code=code, rank=rank, observed=observed,
                   repeat=physical(row) in seen, hit=bool(observed), exact=observed == int(code[-1]),
                   signals=row["signals"], dt=row["times"][1], original=row["paths"][0],
                   reset_upstream=row["paths"][1])
        seen.add(physical(row))


def summarize(rows, opportunities, budget):
    methods = grouped([r for r in rows if r["rank"] <= budget], lambda r: r["method"])
    result = {}
    for label in ("hit", "exact"):
        won = {method: {r["key"] for r in rs if r[label]} for method, rs in methods.items()}
        result[label] = {
            method: dict(solved=len(keys), added=sorted(keys-won["rule"]),
                         lost=sorted(won["rule"]-keys), successful_trials=sum(r[label] for r in methods[method]))
            for method, keys in won.items()}
        result[label]["uniform_expected"] = round(sum(random_hit(r["hits"], budget, label=="exact")
                                                       for r in opportunities), 4)
    result["repeated_tests"] = {method: sum(r["repeat"] for r in rs) for method, rs in methods.items()}
    return result


def run(out):
    _, nets = networks()
    cases = list(execute(nets, BASE / "capture", universe))
    indexed = {(r["key"], r["probe"]): r for r in cases}
    if len(indexed) != 640*len(nets) or not all(r["equal"] for r in cases):
        raise ValueError("Unverified test")
    opportunities = []
    for k, group in grouped(cases, lambda r: r["key"]).items():
        hits = [r for r in group if r["first"][0]]
        opportunities.append(dict(key=k, hits=len(hits), unique=len(set(map(physical, group))),
                                  unique_hits=len(set(map(physical, hits)))))
    rows = [r for k, method, codes in proposals() for r in evaluate(k, method, codes, indexed)]
    if len(rows) != len(nets)*3*(1+2*len(MODELS)):
        raise ValueError("Wrong number of guesses")
    jsonl(out / "space.jsonl.gz", cases)
    jsonl(out / "opportunities.jsonl.gz", opportunities)
    jsonl(out / "evaluations.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", (r for r in rows if not r["exact"]))
    return dict(counts=stats(cases), structures=len(nets),
                admissible=sum(bool(r["hits"]) for r in opportunities),
                physical=sum(r["unique"] for r in opportunities),
                physical_hits=sum(r["unique_hits"] for r in opportunities),
                budget={str(b): summarize(rows, opportunities, b) for b in (1, 3)})


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
