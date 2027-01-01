"""Stress the single Exp120 feedback advantage with dense fixed PT uncertainty."""
import argparse
from itertools import combinations, product
import sys

from ..core.data import ROOT, write
from ..networks.study import compiled, traces
from ..verification.campaign import responses
from ..verification.retest import clocks
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp120 import BASE as PRIOR, tasks

BASE = ROOT/"evidence/121-transfer"
K = "2091260da9818a8fa372"
GRIDS = dict(original=[20, 40, 60], adjacent=[i+d for i in (20, 40, 60) for d in (-1, 0, 1)],
             dense=list(range(20, 61)))


def experiment():
    nets, items = tasks()
    item, = [r for r in items if r["key"] == K and r["batch"] == "recent"]
    template = nets[item["versions"][0]]
    first, second, (kind, _, expr) = template["blocks"]
    assignment = {f"{pt:02}": dict(template, blocks=[first, second, [kind, pt, expr]])
                  for pt in range(19, 62)}
    return assignment, item["choices"]


def native(out):
    nets, choices = experiment()

    def tests(k, net):
        for name, job in choices.items():
            for i, ts in enumerate(clocks(job["times"])):
                yield dict(job, probe=f"{name}/{i}", times=ts)

    rows, builds = compiled(nets, tests)
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json", builds)
    return dict(assignments=len(nets), actions=len(choices), trajectories=len(rows))


def reports():
    check_native(BASE/"capture")
    nets, choices = experiment()
    trials = iter(read_rows(BASE/"capture/native.jsonl.gz"))
    tables = {view: {name: {} for name in choices} for view in ("full", "no_noise", "no_jitter", "sink")}
    for key, net in sorted(nets.items()):
        for name, job in choices.items():
            paths = []
            for i, ts in enumerate(clocks(job["times"])):
                record = next(trials)
                if (record["key"] != key or record["probe"] != f"{name}/{i}"
                        or record["paths"] != traces(net, dict(job, times=ts))):
                    raise ValueError("Capture or trajectory mismatch")
                paths.append(record["paths"])
            for view, table in tables.items():
                cols = responses(paths[:1] if view == "no_jitter" else paths, 3,
                                 sink=view=="sink", errors=0 if view=="no_noise" else 1)
                for stage, values in enumerate(cols):
                    table[name][(int(key), stage)] = values
    if next(trials, None) is not None:
        raise ValueError("Excess measurements")
    return tables


def check_depth(table, pts):
    # Each action induces the set of opposite-label pairs that share at least one reply.
    worlds = list(product(pts, range(3)))
    pairs = [(a, b) for a, b in combinations(worlds, 2) if a[1] != b[1]]
    shared, outputs = {}, {}
    for name, values in table.items():
        shared[name] = {i for i, (a, b) in enumerate(pairs) if not values[a].isdisjoint(values[b])}
        outputs[name] = {reply: set() for w in worlds for reply in values[w]}
        for i in shared[name]:
            a, b = pairs[i]
            for v in values[a] & values[b]:
                outputs[name][v].add(i)
    one = next((k for k, unresolved in shared.items() if not unresolved), None)
    fixed, witnesses = None, []
    for a, b in combinations(shared, 2):
        unresolved = shared[a] & shared[b]
        if not unresolved:
            if not fixed:
                fixed = [a, b]
        else:
            x, y = pairs[min(unresolved)]
            witnesses.append(dict(tests=[a, b], worlds=[x, y],
                                  common=[min(table[k][x] & table[k][y]) for k in (a, b)]))
    adaptive, failed = None, []
    for name, groups in outputs.items():
        branches = {}
        for v, unresolved in sorted(groups.items()):
            if not unresolved:
                continue
            second = next((k for k, overlap in shared.items() if overlap.isdisjoint(unresolved)), None)
            if second is None:
                failed.append(dict(first=name, reply=v,
                                   remaining={k: pairs[min(overlap & unresolved)] for k, overlap in shared.items()}))
                break
            branches[str(v)] = second
        else:
            if adaptive is None:
                adaptive = dict(first=name, second=branches)
    return dict(single=one, fixed=fixed, adaptive=adaptive, fixed_failures=witnesses,
                adaptive_failures=failed, worlds=len(worlds))


def transfer(tree, table, pts):
    # Reuse the old tree as-is. Unknown replies and false assertions are distinct.
    original = list(product([40, 20, 60], range(3)))
    labels = set()
    failures = []
    def walk(node, active, target, prior):
        if "stage" in node:
            if node["stage"] != target[1]:
                failures.append(dict(world=target, kind="wrong", trail=prior, predicted=node["stage"]))
            return
        name = node["test"]
        grouped = {}
        for value in table[name][target]:
            mask = sum(1 << i for i, w in enumerate(original) if active & (1 << i) and value in table[name][w])
            grouped.setdefault(mask, value)
        for mask, value in sorted(grouped.items()):
            path = prior+[[name, value]]
            if not mask:
                failures.append(dict(world=target, kind="unrecognized", trail=path))
            else:
                walk(node["branches"][str(mask)], mask, target, path)
    for w in product(pts, range(3)):
        walk(tree, 511, w, [])
    for f in failures:
        labels.add(f["world"])
    return dict(unsafe=len({f["world"] for f in failures if f["kind"]=="wrong"}),
                unrecognized=len({f["world"] for f in failures if f["kind"]=="unrecognized"}),
                affected=len(labels), failures=failures)


def run(out):
    check_native(PRIOR/"result")
    source, = [r for r in read_rows(PRIOR/"result/policies.jsonl.gz") if r["key"]==K and r["batch"]=="recent"]
    tree = source["all"]["fixed"]["tree"]
    tables = reports()
    proofs, summary, reuse = [], {}, []
    for grid, pts in GRIDS.items():
        s = {}
        for view, table in tables.items():
            result = check_depth(table, pts)
            proofs.append(dict(grid=grid, view=view, **result))
            s[view] = [1 if result["single"] else 2 if result[m] else ">2" for m in ("fixed", "adaptive")]
        attempt = transfer(tree, tables["full"], pts)
        reuse.extend(dict(grid=grid, **r) for r in attempt.pop("failures"))
        summary[grid] = dict(s, transfer=attempt)
    jsonl(out/"certificates.jsonl.gz", proofs)
    jsonl(out/"failed_reuse.jsonl.gz", reuse)
    write(out/"reference_tree.json", tree)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--native", action="store_true")
    opts, sys.argv[1:] = p.parse_known_args()
    command(native if opts.native else run, __doc__)
