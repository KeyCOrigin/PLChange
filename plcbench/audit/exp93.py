"""Separate uncertainty in future traces from uncertainty about a binary risk decision."""
from collections import Counter
from ..core.data import ROOT
from ..native.graph import BASE, config, load_graphs
from ..verification.uncertain import ObservationIndex
from .common import archive, command, grouped, jsonl, read_rows

MODES = ("inputs", "last", "all")


def measure(index, r, q):
    word, policy = r["prefix"], r["policy"]
    variants = {"inputs": None, "last": "?" * (len(q) - 1) + q[-1], "all": q}
    out = {}
    previous = None
    for mode, obs in variants.items():
        states = index.observe(word, obs)
        if not states or (previous is not None and not states.keys() <= previous.keys()):
            raise ValueError("Actual path missing or nonmonotone filtering")
        result = index.decide(states, policy)
        for item in result["examples"].values():
            prelude = item["prelude"]
            start = index.graph.run(prelude)[0]
            state, bits = index.graph.run(word, start)
            if state != item["state"] or (obs and any(a not in ("?", b) for a, b in zip(obs, bits))):
                raise ValueError("Start does not replay with the declared observations")
        out[mode] = result
        previous = states
    actual = index.graph.run(word)[0]
    cold = index.decide({actual: index.graph.initial}, policy)["answer"]
    return dict(id=r["id"], block=r["block"], policy=policy, q=q, cold=cold, modes=out)


def stats(rows):
    result = {}
    for mode in MODES:
        c = Counter()
        for r in rows:
            v = r["modes"][mode]
            c["n"] += 1
            c[v["answer"]] += 1
            c["behavior_ambiguous"] += int(v["behaviors"] > 1)
            c["decision_only"] += int(v["behaviors"] > 1 and v["answer"] != "unknown")
            if v["answer"] == "unknown":
                c["could_miss" if r["cold"] == "preserved" else "could_overcall"] += 1
            elif v["answer"] != r["cold"]:
                raise ValueError("A conclusive answer omitted a feasible start")
        result[mode] = dict(c)
    return result


def run(out):
    indices = {key: ObservationIndex(g) for key, g in load_graphs().items()}
    q = {r["id"]: r["q"] for r in read_rows(BASE / "traces.jsonl.gz")}
    rows = [measure(indices[config(r)], r, q[r["id"]]) for r in archive("data/micro")]
    gold = {r["id"]: r["label"] for r in archive("gold/labels")}
    old = {r["id"]: r["results"]["paired"]["fallback"] for r in
           read_rows(ROOT / "evidence/87-history/v1.jsonl.gz")}
    conflicts = []
    for r in rows:
        if gold[r["id"]] != r["cold"] or old[r["id"]] != (r["modes"]["inputs"]["behaviors"] > 1):
            conflicts.append(r["id"])
    jsonl(out / "rows.jsonl.gz", rows)
    jsonl(out / "ambiguous.jsonl.gz", (r for r in rows if r["modes"]["inputs"]["answer"] == "unknown"))
    return dict(overall=stats(rows), crosscheck_conflicts=conflicts,
                block={k: stats(rs) for k, rs in grouped(rows, lambda r: r["block"]).items()},
                policy={k: stats(rs) for k, rs in grouped(rows, lambda r: r["policy"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
