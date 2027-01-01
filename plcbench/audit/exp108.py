"""Find all distinct one-bit observations that remain consistent with opposite stage resets."""
from collections import Counter, defaultdict
from itertools import combinations, product

from ..core.data import ROOT
from ..native.networks import networks
from ..networks.sim import difference, simulate
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp102 import BASE as CLOCKS

BASE = ROOT / "evidence/108-conflicts"


def pack(trace):
    if len(trace) != 16 or set(trace)-set("0123"):
        raise ValueError("Expected 16 scans of Q0 + 2*Q1")
    return sum(int(x) << (2*i) for i, x in enumerate(trace))


def unpack(value):
    return "".join(str((value >> (2*i)) & 3) for i in range(16))


def flips(n, errors):
    for k in range(errors+1):
        for indices in combinations(range(n), k):
            yield sum(1 << i for i in indices)


def collisions(worlds, errors=1):
    """Map each physically distinct received word to all admissible stage/clock pairs."""
    logs = defaultdict(list)
    masks = list(flips(32, errors))
    for i, world in enumerate(worlds):
        value = pack(world["replica"])
        for mask in masks:
            logs[value ^ mask].append(i)
    mixed = {word: ids for word, ids in sorted(logs.items())
             if len({worlds[j]["stage"] for j in ids}) > 1}
    return len(logs), mixed


def separate(worlds, fields):
    def keys(stage):
        return {tuple(w[k] for k in fields) for w in worlds if w["stage"] == stage}
    return keys(0).isdisjoint(keys(1))


def groups():
    prev = ROOT/"evidence/107-readings"
    check_native(prev)
    check_native(CLOCKS/"result")
    check_native(CLOCKS/"capture")
    nets = networks()[1]
    native = {(r["key"], r["probe"]): r["paths"] for r in read_rows(CLOCKS/"capture/runs.jsonl.gz")}
    rows = grouped(read_rows(CLOCKS/"result/results.jsonl.gz"), lambda r: (r["key"], r["base"]))
    for p in read_rows(prev/"groups.jsonl.gz"):
        if p["status"] != "unresolved":
            continue
        k, b = p["key"], p["base"]
        worlds = []
        jobs = rows[k, b]
        for job in jobs:
            observed = native[k, job["probe"]]
            predicted = [simulate(nets[k], job["signals"], job["times"], job["cut"], m) for m in range(3)]
            if observed != predicted or observed != job["paths"]:
                raise ValueError("Runtime mismatch")
            for mask in (1, 2):
                if difference(observed[0], observed[mask], job["cut"]):
                    worlds.append(dict(stage=mask-1, clock=job["probe"], original=observed[0],
                                       replica=observed[mask], times=job["times"]))
        yield dict(key=k, base=b, case=f"{k}-{b}", worlds=worlds, signals=jobs[0]["signals"],
                   times=jobs[0]["times"], cut=jobs[0]["cut"])


def describe(group, word, ids):
    candidates = [group["worlds"][i] for i in ids]
    for w in candidates:
        if (pack(w["replica"]) ^ word).bit_count() > 1:
            raise ValueError("Bad neighborhood")
    fields = {"time": ["clock"], "original": ["original"], "both": ["clock", "original"],
              "clean_copy": ["replica"], "reread": []}
    solves = {name: separate(candidates, keys) for name, keys in fields.items()}
    pair = next(([i, j] for i, j in product(ids, repeat=2)
                 if group["worlds"][i]["stage"] == 0 and group["worlds"][j]["stage"] == 1
                 and group["worlds"][i]["clock"] == group["worlds"][j]["clock"]), None)
    return dict(case=group["case"], observed=unpack(word), candidates=ids, solves=solves,
                same_clock=pair, size=len(ids))


def run(out):
    prev = ROOT/"evidence/107b-history"
    check_native(prev)
    previous = {r["key"]+"-"+r["base"] for r in read_rows(prev/"remaining.jsonl.gz")}
    groups_in, failures, details = list(groups()), [], []
    for g in groups_in:
        n, mixed = collisions(g["worlds"])
        conflicts = [describe(g, word, ids) for word, ids in mixed.items()]
        failures.extend(conflicts)
        details.append(dict(case=g["case"], logs=n, worlds=len(g["worlds"]), ambiguous=len(mixed),
                            same_clock=sum(bool(r["same_clock"]) for r in conflicts)))
    if {r["case"] for r in failures} != previous:
        raise ValueError("Different ambiguous groups than Exp107b")
    jsonl(out / "groups.jsonl.gz", groups_in)
    jsonl(out / "inventory.jsonl.gz", details)
    jsonl(out / "conflicts.jsonl.gz", failures)
    return dict(groups=len(groups_in), mixed_groups=len(previous),
                logs=sum(d["logs"] for d in details), ambiguous=len(failures),
                same_clock=sum(bool(r["same_clock"]) for r in failures),
                counts=dict(Counter(str(r["size"]) for r in failures)),
                resolved={k: sum(r["solves"][k] for r in failures) for k in failures[0]["solves"]})


if __name__ == "__main__":
    command(run, __doc__)
