"""Cyclic, single-solution ranking stress after selection using known test outcomes."""
import argparse
from collections import Counter
from pathlib import Path
import sys

from ..audit.common import command, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp113 import BLIND, data, tables
from ..core.data import ROOT, sha
from ..verification.campaign import solve
from .hypothesis_score import load_scores
from .local import MODELS
from .retest_rank import prompt, GRAMMAR, SYSTEM

BASE = ROOT/"evidence/114b-rotate"


def plan(out):
    check_native(BLIND/"result")
    prompts, rows = {}, []
    for k, net, cases, meta in data(BLIND):
        width = len(net["blocks"])
        table = tables(cases, width)["sink"]
        ok = {tag: solve({tag: table[tag]}, width)["status"] == "planned" for tag in cases}
        order = sorted(cases, key=lambda tag: sha((k+"/"+tag).encode()))
        pos, neg = ([t for t in order if ok[t] == flag] for flag in (True, False))
        if not pos or len(neg) < 3:
            continue
        ids = [t for t in order if t in pos[:1]+neg[:3]]
        cycle = []
        for i in range(4):
            tags = ids[i:]+ids[:i]
            text = prompt(net, [cases[t] for t in tags])
            pid = sha(text.encode())
            prompts[pid] = text
            cycle.append(dict(prompt=pid, options=tags, answer=tags.index(pos[0])))
        rows.append(dict(key=k, cycle=cycle, **meta))
    jsonl(out/"prompts.jsonl.gz", (dict(key=k, text=t) for k, t in sorted(prompts.items())))
    jsonl(out/"index.jsonl.gz", rows)
    return dict(instances=len(rows), prompts=len(prompts), fields=GRAMMAR, system=SYSTEM)


def score(out):
    check_native(BASE/"plan")
    index = read_rows(BASE/"plan/index.jsonl.gz")
    answers, summaries = [], {}
    for name in MODELS:
        scores = load_scores(BASE, name, SYSTEM, GRAMMAR)
        per_model = []
        for item in index:
            cycle = item["cycle"]
            slots = [int(scores[p["prompt"]][0]) for p in cycle]
            correct = [p["answer"] for p in cycle]
            physical = [r["options"][s] for r, s in zip(cycle, slots)]
            if sorted(correct) != list(range(4)):
                raise ValueError("Unbalanced answer position")
            per_model.append(dict(model=name, key=item["key"], positions=slots, chosen=physical,
                                  correct=correct, hits=sum(a==b for a, b in zip(slots, correct))))
        answers.extend(per_model)
        summaries[name] = dict(hits=sum(r["hits"] for r in per_model),
                               all_four=sum(r["hits"]==4 for r in per_model),
                               physical_same=sum(len(set(r["chosen"]))==1 for r in per_model),
                               position_same=sum(len(set(r["positions"]))==1 for r in per_model),
                               slots=dict(Counter(str(i) for r in per_model for i in r["positions"])))
    jsonl(out/"decisions.jsonl.gz", answers)
    jsonl(out/"failures.jsonl.gz", (r for r in answers if r["hits"] != 4))
    return dict(instances=len(index), presentations=len(index)*4, models=summaries)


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
