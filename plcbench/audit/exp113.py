"""Frozen clock-uncertain active campaigns on old and unseen two/three-stage slices."""
import argparse
from collections import Counter
import sys

from ..core.data import ROOT, write
from ..networks.chains import shape
from ..networks.study import compiled, expand, SEEN, HOLDOUT, traces
from ..networks.sim import probes
from ..verification.campaign import responses, solve, audit
from ..verification.retest import clocks
from .common import command, jsonl, read_rows
from .exp97 import check_native

REG = ROOT/"evidence/113a-campaign"
BLIND = ROOT/"evidence/113b-campaign"


def variants(key, net):
    for r in probes(net):
        for j, ts in enumerate(clocks(r["times"])):
            yield dict(r, probe=f"{r['probe']}/{j}", times=ts)


def native(base, out):
    _, _, nets = expand(SEEN if base == REG else HOLDOUT)
    rows, builds = compiled(nets, variants)
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(instances=len(nets), traces=len(rows))


def data(base):
    check_native(base/"capture")
    src = SEEN if base == REG else HOLDOUT
    check_native(src/"result")
    _, templates, nets = expand(src)
    old = expand(SEEN)[1] if base == BLIND else {}
    seen = {t["topology"] for t in old.values()}
    literals = {k for k, t in templates.items() if not t["symbolic"]}
    stream = iter(read_rows(base/"capture/native.jsonl.gz"))
    for k, net in sorted(nets.items()):
        cases = {}
        for r in probes(net):
            outcomes = []
            for j, ts in enumerate(clocks(r["times"])):
                trial = next(stream)
                if trial["key"] != k or trial["probe"] != f"{r['probe']}/{j}":
                    raise ValueError("Incorrect native ordering")
                outcomes.append(trial["paths"])
            cases[r["probe"]] = dict(r, paths=outcomes)
        yield k, net, cases, dict(source="literal" if k in literals else "conditional",
                                   topology=shape(net), prior_shape=shape(net) in seen)
    if next(stream, None) is not None:
        raise ValueError("Unused compiled observations")


def tables(cases, width):
    stable, nominal, exact, both, fixed = {}, {}, {}, {}, {}
    for tag, r in cases.items():
        paths = r["paths"]
        stable[tag] = responses(paths, width)
        nominal[tag] = responses(paths[:1], width)
        exact[tag] = responses(paths, width, errors=0)
        both[tag] = responses(paths, width, sink=False)
        if r["times"][1] == 20:
            fixed[tag] = stable[tag]
    return dict(sink=stable, nominal=nominal, clean=exact, both=both, fixed20=fixed)


def total(rows):
    result = dict(cases=len(rows))
    for name in ("sink", "nominal", "clean", "both", "fixed20"):
        plans = [r["views"][name] for r in rows]
        ok = [p for p in plans if p["status"] == "planned"]
        result[name] = dict(solved=len(ok), rounds=dict(Counter(str(p["rounds"]) for p in ok)),
                            worst_total=sum(p["rounds"] for p in ok),
                            fixed_total=sum(len(p["fixed"]) for p in ok),
                            ordered_total=sum(p["prefix"] for p in ok))
    return result


def run(base, out):
    rows, errors = [], []
    count = 0
    for k, net, cases, flags in data(base):
        for tag, r in cases.items():
            for i, ts in enumerate(clocks(r["times"])):
                check = traces(net, dict(r, times=ts))
                count += 1
                if check != r["paths"][i]:
                    errors.append(dict(key=k, test=tag, clock=i, actual=r["paths"][i], python=check))
        width = len(net["blocks"])
        plans, checked = {}, {}
        for name, table in tables(cases, width).items():
            plans[name] = solve(table, width)
            checked[name] = audit(plans[name], table, width)
        rows.append(dict(flags, key=k, width=width, views=plans, verified_responses=checked, tests=len(cases)))
    jsonl(out/"policies.jsonl.gz", rows)
    jsonl(out/"errors.jsonl.gz", errors)
    jsonl(out/"unresolved.jsonl.gz", (r for r in rows if r["views"]["sink"]["status"] != "planned"))
    if errors:
        raise ValueError("Runtime disagreements; do not score")
    return dict(traces=count, discrepancies=len(errors), overall=total(rows),
                strata={f"{source}_{'seen' if old else 'new'}": total(
                    [r for r in rows if r["prior_shape"]==old and r["source"]==source])
                        for source in ("literal", "conditional") for old in (True, False)})


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    p.add_argument("--holdout", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(lambda out: (native if opts.native else run)(BLIND if opts.holdout else REG, out), __doc__)
