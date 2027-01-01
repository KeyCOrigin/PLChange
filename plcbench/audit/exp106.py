"""Recheck all two-clock attribution queries against stored native trajectories."""
from collections import Counter
from itertools import combinations, product

from ..native.networks import networks
from ..verification.handover import resolve
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp102 import BASE


def record(a, b):
    if a["key"] != b["key"] or a["signals"] != b["signals"] or a["cut"] != b["cut"]:
        raise ValueError("Mismatched input")
    return dict(key=a["key"], times=[a["times"], b["times"]], signals=a["signals"],
                cut=a["cut"], position=b["position"])


def available(a, b):
    result = []
    for idx, r in enumerate((a, b)):
        for stage, first in enumerate(r["first"]):
            if first:
                x = r["paths"][1+stage]
                values = {"first": first, "time_ms": r["times"][b["position"]]}
                for scan, word in enumerate(x):
                    values[f"q0@{scan}"] = int(word) % 2
                    values[f"q1@{scan}"] = int(word) // 2
                result.append((stage, idx, values))
    return result


def qualifies(measurements, fields, tolerance):
    # Check for any identical response compatible with both possible stages.
    labels = {}
    for stage, _, vs in measurements:
        options = [[vs[k]] if k != "time_ms" else range(vs[k]-tolerance, vs[k]+tolerance+1) for k in fields]
        for reading in product(*options):
            if labels.setdefault(reading, stage) != stage:
                return False
    return True


def certify(ans, refs, tolerance):
    expected = {(i, s, v["first"]) for s, i, v in refs}
    got = {(w["clock"], w["stage"], w["first"]) for w in ans["compatible"]}
    if got != expected:
        raise ValueError("Native and Python hypothesis sets differ")
    if ans["status"] != "unresolved":
        return
    names = list(refs[0][-1])
    singles = [k for k in names if qualifies(refs, [k], tolerance)]
    if set(singles) != set(ans["single_readings"]):
        raise ValueError("Wrong discriminator")
    if not singles:
        pair = ans["pair"]
        if pair and (len(pair) != 2 or not qualifies(refs, pair, tolerance)):
            raise ValueError("Pair can give a false attribution")
        if not pair and any(qualifies(refs, p, tolerance) for p in combinations(names, 2)):
            raise ValueError("Missed a query pair")


def evaluate(a, b, net):
    rec = record(a, b)
    refs = available(a, b)
    exact = resolve(rec, net)
    certify(exact, refs, 0)
    nominal = [s for s, idx, _ in refs if idx == 0]
    row = dict(key=a["key"], base=a["probe"], alt=b["probe"], status=exact["status"],
               stages=exact["stages"], nominal=nominal,
               overconfident=len(nominal)==1 and exact["status"]=="unresolved")
    if exact["status"] != "unresolved":
        return row
    noisy = resolve(rec, net, error_ms=1)
    certify(noisy, refs, 1)
    for label, answer in (("exact", exact), ("noisy", noisy)):
        fields = answer["single_readings"]
        row[label] = dict(singles=fields, pair=answer["pair"],
                          before=any(f.startswith("q") and int(f.split("@")[1]) < a["cut"] for f in fields),
                          after=any(f.startswith("q") and int(f.split("@")[1]) >= a["cut"] for f in fields))
    return row


def summary(rows, label):
    data = [r[label] for r in rows if label in r]
    return dict(unresolved=len(data), time=sum("time_ms" in r["singles"] for r in data),
                first=sum("first" in r["singles"] for r in data),
                before=sum(r["before"] for r in data), after=sum(r["after"] for r in data),
                one=sum(bool(r["singles"]) for r in data), need_two=sum(bool(r["pair"]) for r in data),
                remaining=sum(not (r["singles"] or r["pair"]) for r in data))


def run(out):
    check_native(BASE/"result")
    _, nets = networks()
    rows = read_rows(BASE/"result/results.jsonl.gz")
    records = []
    for rs in grouped(rows, lambda r: (r["key"], r["base"])).values():
        for alt in rs[1:]:
            records.append(evaluate(rs[0], alt, nets[alt["key"]]))
    jsonl(out / "queries.jsonl.gz", records)
    jsonl(out / "unsafe_nominal.jsonl.gz", (r for r in records if r["overconfident"]))
    jsonl(out / "still_ambiguous.jsonl.gz", (r for r in records if "noisy" in r and
                                             not (r["noisy"]["singles"] or r["noisy"]["pair"])))
    return dict(queries=len(records), classifications=dict(Counter(r["status"] for r in records)),
                wrong_certainty=sum(r["overconfident"] for r in records),
                nominal_single=sum(len(r["nominal"]) == 1 for r in records),
                exact=summary(records, "exact"), noisy=summary(records, "noisy"))


if __name__ == "__main__":
    command(run, __doc__)
