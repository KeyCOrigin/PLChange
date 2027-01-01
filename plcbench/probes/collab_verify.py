"""Audit Exp95 inputs and score a single observation without ever guessing a hidden history."""
from ..audit.blocks import Block
from ..audit.common import command, digest, jsonl, read_rows
from ..core.data import read
from ..native.graph import BASE as REF, config, first, load_graphs
from .collab_plan import BASE, history, pairs


def tool(worlds, field, value):
    answers = {r["answer"] for r in worlds if r[field] == value}
    return next(iter(answers)) if len(answers) == 1 else None


def routing_trials(data, truth):
    result = []
    for a, b in pairs(data):
        worlds = (truth[a["id"]], truth[b["id"]])
        good = [f for f in ("m", "Q") if worlds[0][f] != worlds[1][f]]
        if len(good) != 1 or worlds[0]["answer"] == worlds[1]["answer"]:
            raise ValueError("Not a resolvable contrast")
        result.append(dict(id=b["id"], group=b["group"], field=good[0], worlds=worlds))
    return result


def verify():
    base = BASE / "capture"
    if read(base / "toolchain.json") != read(REF / "toolchain.json"):
        raise ValueError("Changed native build")
    for d in (base, BASE / "plan"):
        for k, v in read(d / "digests.json").items():
            if digest(d / k) != v:
                raise ValueError("Changed plan or capture")
    graphs = load_graphs(base)
    data = read_rows(BASE / "plan/cases.jsonl.gz")
    traces = read_rows(base / "traces.jsonl.gz")
    truth = {}
    for r, t in zip(data, traces, strict=True):
        g = graphs[config(r)]
        b = Block.from_row(r)
        state = b.run(r["prefix"])
        after = b.migrate(state, "drop_outer")
        ref = g.trace(r["prefix"], r["policy"], r["word"])
        if (r["id"] != t["id"] or history(b, r["prefix"]) != t["table"]
                or state != tuple(t["before"]) or after != tuple(t["after"])
                or any(t[k] != ref[k] for k in ("left", "right", "q"))):
            raise ValueError("History or native trace mismatch")
        for k, start in (("left", state), ("right", after)):
            bits = []
            for u in r["word"]:
                start, q = b.step(start, u)
                bits.append(str(q))
            if "".join(bits) != t[k]:
                raise ValueError("Display and native probe outputs disagree")
        witness = g.witness(state, after)
        if (first(t["left"], t["right"]) != len(witness) or bool(witness) != (r["slot"] == 0)
                or state[-1] != 1):
            raise ValueError("Probe does not distinguish its intended case")
        truth[r["id"]] = dict(id=r["id"], group=r["group"], m=state[1],
                              Q=int(t["q"][-1]), answer=int(bool(witness)))
    return data, truth, routing_trials(data, truth)


def run(out):
    data, truth, routes = verify()
    jsonl(out / "truth.jsonl.gz", truth.values())
    jsonl(out / "routes.jsonl.gz", routes)
    return dict(histories=len(data), pairs=len(routes), risk=sum(t["answer"] for t in truth.values()),
                read_m=sum(r["field"] == "m" for r in routes))


if __name__ == "__main__":
    command(run, __doc__)
