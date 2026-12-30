"""Enumerate the frozen action domain for diagnostics, never for proposal selection."""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from itertools import product
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory

from plcbench.ldagent import neighbors
from plcbench.ldcheck import compare, passes_example
from plcbench.logic import equal
from plcbench.openplc import FLIP, LD
from plcbench.transfer import DATA, Trial
from plcbench.workspace import read, sha, write
from scripts.holdout import FIRST
from scripts.native_openplc import scan_table
from scripts.recheck import BASE

SEEDS = tuple(range(32))


def key_of(p, graph):
    return tuple((v["variable"]["name"], v["variant"]) for _, v in graph.contacts(p.output))


def enumerate_files(p, work, collector):
    """Materialize and validate every binding/polarity combination once per task."""
    original = key_of(p, p.template)
    choices = [[(name, polarity)
                for name in sorted(p.bindings) if p.job["allow_rebind"] or name == old
                for polarity in FLIP] for old, _ in original]
    if any(not x for x in choices):
        raise ValueError("Missing contact binding")
    records, graphs = {}, {}
    shutil.copytree(p.src, work)
    for i, key in enumerate(product(*choices)):
        candidate = deepcopy(p.template)
        distance = 0
        for (_, contact), (name, polarity), (old, sign) in zip(
                candidate.contacts(p.output), key, original, strict=True):
            if name != old:
                contact["variable"] = p.bindings[name]
                distance += 1
            contact["variant"] = polarity
            distance += sign != polarity
        raw = candidate.render()
        (work / LD).write_bytes(raw)
        g = p.reopen(work)
        result = compare(p.name, g)
        graphs[key] = g
        records[key] = dict(id=i, fields=key, digest=sha(raw), distance=distance,
                            behavior=sha(scan_table(g)), validation=result)
        if collector is not None:
            collector[f"space/{p.task}/{i}"] = (p.group, g)
    return original, records, graphs


def perturb(p, original, records, graphs):
    """Vary only choice order, retaining the same witness-based parent selector."""
    locations = list(p.sites)

    @lru_cache(None)
    def adjacent(key):
        items = []
        for a in p.actions(graphs[key]):
            slot = locations.index(a["site"])
            nxt = list(key)
            name, sign = key[slot]
            nxt[slot] = (a.get("bind", name), a.get("variant", sign))
            items.append(tuple(nxt))
        return items

    probes = {}

    def passed(key, example):
        tag = (key, tuple(example["retain"].values()),
               tuple(tuple(x.items()) for x in example["inputs"]))
        if tag not in probes:
            probes[tag] = passes_example(p.name, graphs[key], example)
        return probes[tag]

    rows = []
    for seed in ("first", "reverse", *SEEDS):
        rng = Random(seed)
        visited = [original]
        examples = []
        parents = []
        for step in range(16):
            failure = records[visited[-1]]["validation"]["counterexample"]
            if not failure:
                break
            if failure not in examples:
                examples.append(failure)
            extra = neighbors(examples)

            def score(key):
                return (sum(passed(key, x) for x in examples), sum(passed(key, x) for x in extra))

            for base in sorted(visited, key=score, reverse=True):
                options = [k for k in adjacent(base) if k not in visited]
                if options:
                    break
            if not options:
                break
            nxt = options[0] if seed == "first" else options[-1] if seed == "reverse" else rng.choice(options)
            parents.append(visited.index(base))
            visited.append(nxt)
        if seed == "first":
            for i, k in enumerate(visited[:9]):
                row = read(FIRST / "first" / p.task / f"{i:02d}.json")
                if row["sha256"] != records[k]["digest"] or not equal(row["result"], records[k]["validation"]):
                    raise ValueError(f"Controller mismatch at {p.task}/{i}")
        rows.append(dict(seed=seed, parents=parents, path=[records[k]["id"] for k in visited],
                         solved=len(parents) if records[visited[-1]]["validation"]["passed"] else None))
    return rows


def diagnostics(p, records, paths):
    base = FIRST / "model" / p.task
    rounds = [read(f) for f in sorted(base.glob("*.json"))]
    by_sha = {r["digest"]: r for r in records.values()}
    choices = [by_sha[row["sha256"]] for row in rounds]
    solutions = [r["distance"] for r in records.values() if r["validation"]["passed"]]
    margins = []
    for row in rounds[1:]:
        scores = sorted((s["margin"] for s in row.get("ranking", [])), reverse=True)
        if scores:
            margins.append(dict(step=row["round"], gap=scores[0]-scores[1], best=scores[0]))
    seeds = [r for r in paths if type(r["seed"]) is int]
    return dict(files=len(records), behaviors=len({r["behavior"] for r in records.values()}),
                solutions=len(solutions), shortest=min(solutions, default=None),
                blind_behavior_repeats=len(choices)-len({r["behavior"] for r in choices}),
                false_progress=[r["round"] for r in rounds[1:] if all(r["regressions"])
                                and not r["result"]["passed"]],
                same_parent=sum(n >= 2 for n in Counter(r["base"] for r in rounds[1:]).values()),
                root_restarts=sum(r["base"] == 0 for r in rounds[2:]), margins=margins,
                first=paths[0]["solved"], reverse=paths[1]["solved"],
                solved_by={str(b): sum(bool(r["solved"] and r["solved"] <= b) for r in seeds)
                           for b in (1, 2, 4, 6, 8, 12, 16)})


def dependency_checks():
    garage = Trial("garage-remote").template
    missing = [[i, n["data"]["variable"]["name"]]
               for i, rung in enumerate(garage.body["rungs"], 1) for n in rung["nodes"]
               if n["type"] in ("contact", "coil") and "type" not in n["data"]["variable"]]
    if missing != garage.inferred:
        raise ValueError("Unaccounted missing types")
    station = Trial("station-green")
    graph = station.template
    masks = []
    for vector in product((False, True), repeat=len(graph.inputs)):
        actual = graph.scan((False, False), vector)
        fixed = graph.scan((vector[0], False), (vector[0], False, False))
        masks.append(dict(external=vector, observed=actual, unwritten_zero=fixed, different=actual != fixed))
    return dict(missing_types=missing, strict_requires_type="reject" if missing else "pass",
                registers=masks, changed=sum(r["different"] for r in masks))


def stress(create=False, collector=None):
    summary = {}
    for task in read(DATA / "jobs.json"):
        p = Trial(task)
        with TemporaryDirectory() as tmp:
            origin, records, graphs = enumerate_files(p, Path(tmp)/"project", collector)
        paths = perturb(p, origin, records, graphs)
        summary[task] = diagnostics(p, records, paths)
        data = dict(versions=list(records.values()), trials=paths)
        dest = BASE / "pressure" / (task + ".json")
        if create:
            dest.parent.mkdir(parents=True, exist_ok=True)
            write(dest, data)
        elif not equal(data, read(dest)):
            raise ValueError(task)
    results = dict(dependencies=dependency_checks(), tasks=summary, seeds=list(SEEDS))
    if create:
        write(BASE / "observations.json", results)
    elif not equal(results, read(BASE / "observations.json")):
        raise ValueError("Unexpected stress outcomes")
    return summary


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", action="store_true")
    summary = stress(parser.parse_args().create)
    for k, r in summary.items():
        print(k, r["files"], r["behaviors"], r["solutions"], r["shortest"], r["solved_by"]["8"])
