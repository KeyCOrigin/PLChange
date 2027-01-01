"""Verify the feedback table by direct native string mutations and exact fixed-set enumeration."""
from collections import defaultdict
from itertools import combinations, product

from ..core.data import ROOT
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp121 import BASE as HISTORY, GRIDS

BASE = ROOT/"evidence/121b-proof"


def mutations(word):
    yield word
    for i, ch in enumerate(word):
        for bit in (1, 2, 4):
            yield word[:i]+str(int(ch)^bit)+word[i+1:]


def raw_reports():
    check_native(HISTORY/"capture")
    words = defaultdict(set)
    for row in read_rows(HISTORY/"capture/native.jsonl.gz"):
        name = row["probe"].split("/")[0]
        for i, path in enumerate(row["paths"][1:]):
            words[name, int(row["key"]), i].add(path[8:])
    lookup = defaultdict(dict)
    for (name, pt, i), raw in words.items():
        lookup[name][pt, i] = {v for word in raw for v in mutations(word)}
    return lookup


def fixed(lookup, worlds):
    pairs = [(a, b) for a, b in combinations(worlds, 2) if a[1] != b[1]]
    masks = {}
    for k, table in lookup.items():
        mask = 0
        for i, (a, b) in enumerate(pairs):
            if not table[a].isdisjoint(table[b]):
                mask |= 1 << i
        masks[k] = mask
    # All tested feedback branches together constitute a finite fixed upper bound.
    counts = []
    for n in range(1, 5):
        solutions = []
        for keys in combinations(masks, n):
            remaining = masks[keys[0]]
            for k in keys[1:]:
                remaining &= masks[k]
            if not remaining:
                solutions.append(keys)
        counts.append(len(solutions))
        if solutions:
            return dict(tests=min(solutions, key=lambda ks: sum(int(k.split(".")[0]) for k in ks)),
                        successful_sets=counts, pair_count=len(pairs))
    raise ValueError("Fixed upper bound not found")


def dispatch(table, worlds):
    result = defaultdict(set)
    for w in worlds:
        for value in table[w]:
            result[value].add(w)
    return result


def feedback(lookup, worlds, policy):
    first = policy["first"]
    out = {}
    for value, compatible in sorted(dispatch(lookup[first], worlds).items()):
        labels = sorted({w[1] for w in compatible})
        if len(labels) == 1:
            out[value] = dict(stage=labels[0])
            continue
        key = str(sum(int(c) << (3*i) for i, c in enumerate(value)))
        name = policy["second"][key]
        answers = {}
        for obs, remaining in sorted(dispatch(lookup[name], compatible).items()):
            label, = {w[1] for w in remaining}
            answers[obs] = label
        out[value] = dict(next=name, candidates=labels, answers=answers)
    if len(policy["second"]) != sum("next" in row for row in out.values()):
        raise ValueError("Unused branch")
    return dict(first=first, responses=out)


def run(out):
    check_native(HISTORY/"result")
    tables = raw_reports()
    prior = read_rows(HISTORY/"result/certificates.jsonl.gz")
    proofs, controllers, examples, summary = [], [], [], {}
    for grid, pts in GRIDS.items():
        worlds = list(product(pts, range(3)))
        record, = [r for r in prior if r["grid"]==grid and r["view"]=="full"]
        result = fixed(tables, worlds)
        verified = set()
        for failure in record["fixed_failures"]:
            a, b = map(tuple, failure["worlds"])
            if a[1] == b[1] or a not in worlds or b not in worlds:
                raise ValueError("Invalid comparison pair")
            for k, code in zip(failure["tests"], failure["common"], strict=True):
                s = "".join(str((code >> (i*3)) & 7) for i in range(8))
                if s not in tables[k][a] or s not in tables[k][b]:
                    raise ValueError("Invalid common word")
            verified.add(tuple(sorted(failure["tests"])))
        if len(verified) != 990:
            raise ValueError("Missing pair witness")
        policy = feedback(tables, worlds, record["adaptive"])
        controllers.append(dict(grid=grid, **policy))
        proofs.append(dict(grid=grid, **result))
        chosen = {}
        for v, row in policy["responses"].items():
            if "next" in row and row["next"] not in chosen:
                answers = row["answers"]
                chosen[row["next"]] = dict(first=v, second=min(answers), stage=answers[min(answers)])
        if grid=="dense":
            examples.extend(dict(readings=[r["first"], r["second"]], expected=r["stage"]) for r in chosen.values())
        summary[grid] = dict(fixed=len(result["tests"]), success=result["successful_sets"],
                             replies=len(policy["responses"]), branches=len(chosen),
                             responses_requiring_second=sum("next" in v for v in policy["responses"].values()),
                             verified_pairs=len(verified))
    jsonl(out/"controllers.jsonl.gz", controllers)
    jsonl(out/"fixed.jsonl.gz", proofs)
    jsonl(out/"demos.jsonl", examples)
    return summary


if __name__ == "__main__":
    command(run, __doc__)
