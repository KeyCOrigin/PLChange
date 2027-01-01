"""Acquire native scan graphs and paired direct traces from a local MATIEC checkout."""
from collections import deque
import os

from ..audit.common import archive, command, grouped, jsonl
from ..core.data import ROOT, write
from .bridge import compiled
from .graph import config

CACHE = ROOT / ".plchange-evidence/11-sources"


def build():
    return compiled(os.getenv("MATIEC_SRC", CACHE / "matiec"),
                    os.getenv("IEC2C", CACHE / "build-mat/bin/iec2c"))


def discover(rt, cfg, policies):
    """Discover states from live native buffers, without constructing synthetic internals."""
    initial = rt.cold(cfg)
    todo = deque([(initial, 0)])
    found, checked = {}, set()
    inputs = range(2 if cfg[-1] else 4)
    while todo:
        p, t = todo.popleft()
        s = rt.state(p)
        if s in checked:
            continue
        moves, cuts, successors = [], {}, []
        for u in inputs:
            child = rt.change(p, "full")
            q = rt.scan(child, u, t)
            moves.append((rt.state(child), q))
            successors.append((child, t + (cfg[-1] or 1)))
        for policy in policies:
            child = rt.change(p, policy)
            cuts[policy] = rt.state(child)
            successors.append((child, t))
        item = dict(state=s, moves=moves, cuts=cuts)
        if s in found:
            if item != found[s]:
                raise ValueError(f"Non-Markov projection at {cfg} {s}")
            checked.add(s)
        else:
            found[s] = item
            todo.extend(successors)
    return dict(cfg=cfg, initial=rt.state(initial), states=list(found.values()), revisits=len(checked))


def continuation(row, label):
    # Reproduce the witness, then exercise both levels, including simultaneous reset if applicable.
    probe = (0, 1, 1, 0) if row.get("scan_ms") else (0, 1, 3, 1, 2, 0)
    return tuple(label["witness"]) + probe


def run(out):
    rows = archive("data/micro")
    gold = {r["id"]: r for r in archive("gold/labels")}
    with build() as (rt, info):
        groups = grouped(rows, config)
        graphs = [discover(rt, cfg, sorted({r["policy"] for r in items}))
                  for cfg, items in groups.items()]
        jsonl(out / "graphs.jsonl.gz", graphs)
        traces = []
        for r in rows:
            word = continuation(r, gold[r["id"]])
            rec = rt.trace(config(r), r["prefix"], r["policy"], word)
            traces.append(dict(id=r["id"], suffix=word, **rec))
        jsonl(out / "traces.jsonl.gz", traces)
        write(out / "toolchain.json", info)
    return dict(configs=len(graphs), states=sum(len(g["states"]) for g in graphs),
                revisits=sum(g["revisits"] for g in graphs), direct=len(traces),
                scans=sum(len(r["q"]) + 2*len(r["left"]) for r in traces))


if __name__ == "__main__":
    command(run, __doc__)
