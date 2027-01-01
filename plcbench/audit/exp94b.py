"""Retrospective diagnostic of one-bit measurements, stale outputs and reversed readings."""
from collections import Counter
from ..native.graph import BASE, load_graphs, first, config
from ..native.sensors import SENSORS, tasks
from ..verification.uncertain import ObservationIndex
from ..verification.sensors import BITS, partition, query, read_field, recommend
from ..core.data import read
from .common import command, grouped, jsonl, read_rows


def evaluate(index, task, q, examples, traces):
    cut, prefix = task["policy"], task["prefix"]
    choices, states_by_mode = {}, {}
    for kind, observed in (("all", q), ("stale", q[:-1] + "?"), ("none", None)):
        states = index.observe(prefix, observed)
        states_by_mode[kind] = states
        info = recommend(index, states, cut)
        info["sufficient"] = [f for f in (*BITS, "CV")
                              if all(len(x) == 1 for x in partition(index, states, cut, (f,)).values())]
        choices[kind] = info
    states = states_by_mode["all"]
    outcomes = []
    for label, item in examples.items():
        t = traces[task["id"], label]
        word = examples["risk"]["witness"]
        expected = index.graph.trace(item["prelude"] + prefix, cut, word)
        if (t["prelude"] != item["prelude"] or t["suffix"] != word or
                tuple(t["before"]) != expected["before"] or tuple(t["after"]) != expected["after"] or
                any(t[k] != expected[k] for k in ("q", "left", "right")) or not t["q"].endswith(q)
                or first(t["left"], t["right"]) != (len(word) if label == "risk" else 0)):
            raise ValueError("Native history failed")
        if len(choices["all"]["minimal"][0]) != 1:
            raise ValueError("Expected a resolving bit for this cohort")
        sensor = choices["all"]["minimal"][0][0]
        value = read_field(tuple(t["before"]), task["PV"], sensor)
        answer = query(index, states, cut, sensor, value)
        if answer != label:
            raise ValueError("Incorrect sensor selection")
        outcomes.append(dict(field=sensor, value=value, answer=answer,
                             inverted=query(index, states, cut, sensor, 1-value)))
    return dict(id=task["id"], block=task["block"], policy=cut, choices=choices, outcomes=outcomes)


def stats(rows):
    report = {}
    for k in ("all", "stale", "none"):
        records = [r["choices"][k] for r in rows]
        report[k] = dict(n=len(records), sufficient=dict(Counter(f for r in records for f in r["sufficient"])),
                         cost=dict(Counter(str(len(r["minimal"][0])) if r["minimal"] else "no_solution"
                                           for r in records)))
    report["flipped"] = dict(Counter("wrong" if r["inverted"] in ("risk", "preserved")
                                     and r["answer"] != r["inverted"] else r["inverted"]
                                     for x in rows for r in x["outcomes"]))
    return report


def run(out):
    src = SENSORS / "capture"
    if read(src / "toolchain.json") != read(BASE / "toolchain.json"):
        raise ValueError("Toolchain changed")
    traces = read_rows(src / "traces.jsonl.gz")
    pairs = {(r["id"], r["label"]): r for r in traces}
    indices = {k: ObservationIndex(g) for k, g in load_graphs().items()}
    rows = [evaluate(indices[config(t)], t, q, ex, pairs) for t, q, ex in tasks()]
    if len(traces) != len(pairs) or len(traces) != 2*len(rows):
        raise ValueError("Incomplete or repeated native cases")
    jsonl(out / "rows.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", (dict(id=r["id"], mode=mode, **f)
          for r in rows for mode, rec in r["choices"].items() for f in rec["failures"]))
    return dict(overall=stats(rows), policy={k: stats(rs) for k, rs in grouped(rows, lambda r: r["policy"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
