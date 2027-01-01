"""Offline four-way first-test ranking with a reversed-order intervention."""
import argparse
from collections import Counter
from pathlib import Path
import sys

from ..audit.common import command, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp113 import BLIND, data, tables
from ..core.data import ROOT, sha
from ..networks.native import st_expr
from ..networks.sim import probes
from ..networks.study import HOLDOUT, expand
from ..verification.campaign import solve
from .hypothesis_score import load_scores
from .local import MODELS

BASE = ROOT/"evidence/114-local"
GRAMMAR = ("0123",)
SYSTEM = "Choose the most diagnostic simulation. Reply with a single digit from 0 to 3."


def shortlist(net):
    jobs = list(probes(net))
    period = (max(pt for _, pt, _ in net["blocks"])+2)//3 or 1
    high = (1 << net["ports"])-1
    wanted = [[high]*16, [0]*16, [high*int(1 <= i <= 10) for i in range(16)],
              [high*(i % 2) for i in range(16)]]
    chosen = {}
    for words in wanted:
        for j in jobs:
            if j["times"][1] == period and j["signals"] == words:
                chosen[j["probe"]] = j
                break
    for j in jobs:
        if len(chosen) == 4:
            break
        chosen[j["probe"]] = j
    return list(chosen.values())


def prompt(net, choices):
    width = len(net["blocks"])
    lines = ["PLC scans 0..15 execute these stages in order. Start cold."]
    for i, (kind, pt, expr) in enumerate(net["blocks"]):
        dur = f", PT={pt}ms" if pt else ""
        lines.append(f"stage{i}={kind.upper()}({st_expr(expr, net['ports'], width)}{dur})")
    lines += ["Before scan 8 exactly one unknown stage is reset. All other stages continue.",
              f"You observe only stage{width-1}.Q at scans 8..15, with up to one wrong bit.",
              "Any one timestamp after scan 0 may shift by 1 ms in either direction.",
              "Choose a test that guarantees separation between all possible reset stages.",
              "Indices are zero-based. Input words are decimal, bitIn0 is the least significant bit."]
    for i, job in enumerate(choices):
        lines.append(f"{i}: period {job['times'][1]}ms, words " + " ".join(map(str, job["signals"])))
    return "\n".join(lines+["Which test (0, 1, 2, or 3)?"])


def plan(out):
    _, _, nets = expand(HOLDOUT)
    prompts, mapping = {}, []
    for k, net in sorted(nets.items()):
        choices = shortlist(net)
        if len(choices) != 4:
            continue
        item = dict(key=k, tests=[j["probe"] for j in choices])
        for label, jobs in (("forward", choices), ("reverse", choices[::-1])):
            text = prompt(net, jobs)
            pid = sha(text.encode())
            prompts[pid] = text
            item[label] = pid
        mapping.append(item)
        if len(mapping) == 32:
            break
    jsonl(out/"prompts.jsonl.gz", (dict(key=k, text=v) for k, v in sorted(prompts.items())))
    jsonl(out/"index.jsonl.gz", mapping)
    return dict(instances=len(mapping), total=len(nets), prompts=len(prompts),
                system=SYSTEM, fields=GRAMMAR)


def score(out):
    check_native(BASE/"plan")
    check_native(BLIND/"result")
    predictions = {n: load_scores(BASE, n, SYSTEM, GRAMMAR) for n in MODELS}
    mapping = {r["key"]: r for r in read_rows(BASE/"plan/index.jsonl.gz")}
    results = []
    for k, net, cases, meta in data(BLIND):
        if k not in mapping:
            continue
        row = mapping[k]
        width = len(net["blocks"])
        possible = tables(cases, width)["sink"]
        ok = [solve({tag: possible[tag]}, width)["status"] == "planned" for tag in row["tests"]]
        models = {}
        for model, scores in predictions.items():
            a, b = (int(scores[row[order]][0]) for order in ("forward", "reverse"))
            models[model] = dict(first=a, reversed_slot=b, original_hit=ok[a],
                                 reversed_hit=ok[3-b], stable=a == 3-b, slot=a == b)
        results.append(dict(meta, **row, ok=ok, models=models))
    if set(mapping) != {r["key"] for r in results}:
        raise ValueError("Missing score")
    jsonl(out/"decisions.jsonl.gz", results)
    jsonl(out/"failures.jsonl.gz", (r for r in results if any(not x["original_hit"] for x in r["models"].values())))
    report = {}
    for n in MODELS:
        predictions = [r["models"][n] for r in results]
        report[n] = dict(slot_counts=dict(Counter(str(r["first"]) for r in predictions)),
                         **{k: sum(r[k] for r in predictions) for k in
                            ("original_hit", "reversed_hit", "stable", "slot")})
    return dict(total=len(results), available=sum(any(r["ok"]) for r in results),
                all_pass=sum(all(r["ok"]) for r in results), fixed_high=sum(r["ok"][0] for r in results),
                reverse_first=sum(r["ok"][3] for r in results), uniform=sum(sum(r["ok"]) for r in results)/4,
                models=report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--generate", choices=MODELS)
    p.add_argument("--output-dir", type=Path)
    opts, sys.argv[1:] = p.parse_known_args()
    if opts.generate:
        from .propose_local import inference
        inference(opts.output_dir or BASE/opts.generate, opts.generate, "mps", BASE, GRAMMAR, SYSTEM)
    else:
        command(plan if opts.plan else score, __doc__)
