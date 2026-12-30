"""Hold the balanced controller fixed, changing only how ties are resolved."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import shutil

from plcbench.ldagent import evaluate
from plcbench.logic import equal
from plcbench.openplc import LD
from plcbench.refit import prepare
from plcbench.transfer import DATA, Trial
from plcbench.workspace import ROOT, read, sha, write
from scripts.pressure import SEEDS

DEST = ROOT / "evidence/27-results/order.json"


def paths(task, native, treatment=None, folder=None):
    p = Trial(task)
    control = (folder or ROOT/"evidence/24-balanced")/"first"/task
    nodes, trials, edges, menus = [], [], {}, {}
    with TemporaryDirectory() as tmp:
        work = Path(tmp)/"project"
        shutil.copytree(p.src, work)
        original = p.reopen(work)
        for seed in ("first", "reverse", *SEEDS):
            rng = Random(seed)
            prefix, examples, used = [], [], Counter()
            graphs = [original]
            seen = {sha(p.original)}
            result, _ = evaluate(p, original, examples)
            for i in range(1, 9):
                # Same full prefix implies identical parents and observed examples.
                tag = tuple(prefix)
                if tag not in menus:
                    plan, bodies = prepare(p, graphs, seen, examples, True, True, used, treatment)
                    if plan is None:
                        menus[tag] = []
                    else:
                        menus[tag] = [(plan["base"], plan["candidates"][j]["actions"], bodies[j])
                                      for j in plan["eligible"]]
                choices = menus[tag]
                if not choices:
                    break
                pick = 0 if seed == "first" else len(choices)-1 if seed == "reverse" else rng.randrange(len(choices))
                parent, edits, raw = choices[pick]
                edge = tag, pick
                if edge not in edges:
                    (work/LD).write_bytes(raw)
                    graph = p.reopen(work)
                    digest = sha(graph.render())
                    result, _ = evaluate(p, graph, examples)
                    if digest not in native or digest in seen:
                        raise ValueError("Unknown file")
                    edges[edge] = len(nodes), graph
                    nodes.append(dict(prefix=prefix.copy(), base=parent, pick=pick, choices=len(choices),
                                      actions=edits, sha256=digest, validation=result))
                else:
                    idx, graph = edges[edge]
                    digest = nodes[idx]["sha256"]
                    result = nodes[idx]["validation"]
                    witness = result["counterexample"]
                    if witness and witness not in examples:
                        examples.append(witness)
                if seed == "first":
                    saved = read(control / f"{i:02d}.json")
                    if (saved["sha256"], saved["base"], saved["result"]) != (digest, parent, result):
                        raise ValueError("Control drift")
                used[parent] += 1
                seen.add(digest)
                prefix.append(edges[edge][0])
                graphs.append(graph)
                if result["passed"]:
                    break
            trials.append(dict(seed=seed, path=prefix, solved=len(prefix) if result["passed"] else None))
    return dict(nodes=nodes, trials=trials, successes=sum(bool(t["solved"]) for t in trials[2:]))


def check(create=False):
    native = read(ROOT/"evidence/26-native/summary.json")["files"]
    data = {k:paths(k, native) for k in read(DATA/"jobs.json")}
    if create:
        write(DEST, data)
    elif not equal(data, read(DEST)):
        raise ValueError("Order-stress rerun differs")
    return {k:dict(random=v["successes"], reverse=v["trials"][1]["solved"], nodes=len(v["nodes"]))
            for k, v in data.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    print(check(parser.parse_args().create))
