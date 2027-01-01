"""Replay candidate reset explanations with both admissible times and both stages."""
from collections import Counter

from ..audit.common import command, grouped, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp104 import BASE
from ..native.networks import networks
from ..networks.sim import difference, simulate
from .hypothesis_score import load_scores
from .local import MODELS
from .missing_time import CASES, GRAMMAR, INSTRUCTION, decode


def candidates():
    check_native(CASES/"plan")
    scores = {n: load_scores(CASES, n, INSTRUCTION, GRAMMAR) for n in MODELS}
    for item in read_rows(CASES/"plan/index.jsonl.gz"):
        methods = {n: s[item["key"]] for n, s in scores.items()}
        methods.update(diagonal=["001", "111"], opposite=["011", "101"])
        for method, codes in methods.items():
            yield dict(item, method=method, proposals=decode(item, codes))


def oracle():
    check_native(BASE/"result")
    native = {r["key"]+"-"+r["base"]: r for r in read_rows(BASE/"result/swaps.jsonl.gz")}
    _, nets = networks()
    for rec in read_rows(CASES/"plan/observations.jsonl.gz"):
        net = nets[rec["key"]]
        saved = native[rec["case"]]
        matrix = []
        for ts in rec["times"]:
            paths = [simulate(net, rec["signals"], ts, rec["cut"], m) for m in range(3)]
            if paths != saved["paths"][saved["times"].index(ts)]:
                raise ValueError("Native trajectories do not match")
            matrix.append([difference(paths[0], p, rec["cut"]) for p in paths[1:]])
        yield dict(case=rec["case"], matrix=matrix)


def check(record, matrix):
    expected = {(i, j) for i, row in enumerate(matrix) for j, v in enumerate(row) if v}
    trials = []
    for r in record["proposals"]:
        actual = matrix[r["time"]][r["stage"]]
        trials.append(dict(r, actual=actual, supported=bool(actual), exact=actual == r["first"]))
    found = {(t["time"], t["stage"]) for t in trials if t["supported"]}
    missing = sorted(expected-found)
    return dict(record, trials=trials, absent=missing, covered=bool(expected) and not missing,
                precise=bool(expected) and not missing and all(t["exact"] for t in trials))


def aggregate(rows):
    groups = grouped(rows, lambda r: r["case"])

    def hypotheses(r):
        return tuple(sorted((t["time"], t["stage"]) for t in r["trials"]))

    def at(budget):
        used = [t for r in rows for t in r["trials"][:budget]]
        supported = sum(t["supported"] for t in used)
        total = sum(len(r["absent"])+sum(t["supported"] for t in r["trials"]) for r in rows)
        return dict(checked=len(used), unchecked=4*len(rows)-len(used),
                    found=supported, missed=total-supported, exact=sum(t["exact"] for t in used))

    return dict(pairs=len(groups), presentations=len(rows), first=at(1), two=at(2),
                both=sum(r["covered"] for r in rows), precise=sum(r["precise"] for r in rows),
                all_orders=sum(all(r["covered"] for r in rs) for rs in groups.values()),
                stable=sum(len(set(map(hypotheses, rs))) == 1 for rs in groups.values()),
                top_codes=dict(Counter(r["trials"][0]["code"] for r in rows)))


def run(out):
    answers = list(oracle())
    lookup = {r["case"]: r["matrix"] for r in answers}
    if not all(sorted(sum(matrix, []))[:2] == [0, 0] and all(sum(bool(x) for x in g) == 1
               for g in [*matrix, *zip(*matrix)]) for matrix in lookup.values()):
        raise ValueError("Not paired single-stage hypotheses")
    results = [check(r, lookup[r["case"]]) for r in candidates()]
    jsonl(out / "oracle.jsonl.gz", answers)
    jsonl(out / "trials.jsonl.gz", results)
    jsonl(out / "failures.jsonl.gz", (r for r in results if not r["precise"]))
    return dict(cases=len(answers), exhaustive=len(answers)*4, compatible=len(answers)*2,
                undetermined=len(answers), unique_after_observation=len(answers)*2,
                uniform_two=dict(expected_supported=1, chance_both="1/6"),
                methods={m: aggregate(rs) for m, rs in grouped(results, lambda r: r["method"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
