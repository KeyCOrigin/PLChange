"""Exp45: support audit and a separate, training-only second-probe intervention."""
import argparse
from collections import Counter
from itertools import product
from statistics import mean

from plcbench.repair_xml import predict
from plcbench.workspace import ROOT, read, write, dump
from scripts.adaptive_xml import archive
from scripts.failure_rank import corpus
from scripts.negative_sampling import assess, prepare, train, DEST as ORIGINAL

DEST = ROOT/"evidence/45-matched"
ARMS = ("true_negative", "failed", "pass_first", "miss_first", "pass_last", "miss_last",
        "earlier", "later")


def stratify(obs, positive, negatives):
    ((first, label),) = obs["tests"]
    if predict(obs, positive, first) != label:
        raise ValueError("Training positive is inconsistent")
    vectors = ["".join(x) for x in product("01", repeat=obs["width"])]
    errors = {v: [predict(obs, positive, v) != predict(obs, a, v) for a in negatives]
              for v in vectors}
    counts = [sum(flags) for flags in zip(*errors.values())]
    # This checks for data support before considering the new intervention.
    original = sum(errors[first])
    ranks = {v:abs(len(negatives)-2*sum(flags)) for v,flags in errors.items()
             if v != first and 0 < sum(flags) < len(negatives)}
    if not ranks:
        raise ValueError("Second-probe intervention unsupported")
    tied = sorted(v for v,cost in ranks.items() if cost == min(ranks.values()))
    half = len(negatives)//2
    pools = dict(earlier=negatives[:half], later=negatives[-half:])
    for order, v in [("first", tied[0]), ("last", tied[-1])]:
        masks = list(zip(negatives, errors[v], strict=True))
        pools["pass_"+order] = [a for a,wrong in masks if not wrong]
        pools["miss_"+order] = [a for a,wrong in masks if wrong]
    return pools, dict(visible=first, missed=original, n=len(negatives), counts=counts,
                       best=tied, labels=[predict(obs, positive, v) for v in tied])


def check(save=False):
    test, inputs, pairs, train_ids = corpus()
    if not set(pairs) <= train_ids or {t["id"] for t in test} & train_ids:
        raise ValueError("Split overlap")
    pools, _ = prepare(inputs, pairs)
    audit, census = {}, Counter()
    for k,(positive,_) in pairs.items():
        subsets, a = stratify(inputs[k], positive, pools[k]["true_negative"])
        pools[k].update(subsets)
        audit[k] = a
        census.update(tasks=1, alternatives=a["n"], all_pass=int(a["missed"]==0),
                      all_miss=int(a["missed"]==a["n"]), paired=int(0<a["missed"]<a["n"]),
                      equal_error_count=int(len(set(a["counts"]))==1), second_probe=1,
                      tied=int(len(a["best"])>1))
    if census["paired"]:
        raise ValueError("Original difficulty comparison now has support. Review protocol.")
    runs = {f"{arm}-{s}":train(inputs, pairs, pools, arm, s) for arm in ARMS for s in range(5)}
    cases = assess(test, inputs, runs)
    controls = read(ORIGINAL/"report.json")["arms"]
    results = {}
    for arm in ARMS:
        rows = []
        for s in range(5):
            chosen = set(runs[f"{arm}-{s}"]["forward"])
            base = set(runs[f"true_negative-{s}"]["forward"])
            if arm in ("true_negative","failed") and len(chosen) != controls[arm][s]["passed"]:
                raise ValueError("Control drift")
            rows.append(dict(passed=len(chosen), gained=sorted(chosen-base), lost=sorted(base-chosen)))
        # Equal task weights, as each epoch samples exactly one example per task.
        results[arm] = dict(seeds=rows, mean_size=round(mean(mean(map(len,p[arm])) for p in pools.values()),4),
                            candidates=sum(len(p[arm]) for p in pools.values()))
    summary = dict(support=dict(census), evaluation=len(test), results=results)
    detail = dict(audit=audit, pools=pools, runs=runs, cases=cases)
    archive(DEST/"trials.json.gz", dump(detail).encode(), save)
    if save:
        write(DEST/"report.json", summary)
    if summary != read(DEST/"report.json"):
        raise ValueError("Sampling regression drift")
    print(summary["support"])
    for name,r in results.items():
        print(name, [x["passed"] for x in r["seeds"]], r["mean_size"], r["candidates"])
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    check(p.parse_args().save)
