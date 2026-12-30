"""Small, separate training diagnostic. Never updates the LLM or the PLC editing policy."""
from collections import Counter, defaultdict
from copy import deepcopy
from math import exp, log1p, sqrt, tanh
from random import Random
import re
from statistics import mean
from pathlib import Path
import argparse

from plcbench.logic import equal
from plcbench.openplc import Diagram, Project
from plcbench.transfer import DATA, FieldDiagram, Trial
from plcbench.workspace import ROOT, read, write
from scripts.holdout import FIRST
from scripts.pressure import key_of
from scripts.recheck import BASE

OUT = ROOT / "evidence/25-training"
FEATURES = ["qwen_margin", "binding", "ticket_mentions_binding", "negated",
            "same_signal_repeated", "relative_site"]
RATES = (0.01, 0.25, 3.0)
SEEDS = range(5)
EPOCHS = (0, 1, 2, 4, 8, 16, 32, 64)


def distance(key, targets):
    return min(sum((a != b) + (c != d) for (a, c), (b, d) in zip(key, goal, strict=True))
               for goal in targets)


def dataset(task, old):
    if old:
        p = Project(task)
        folder = ROOT / "evidence/16-probe" / (p.job["split"]+"-model") / task
    else:
        p = Trial(task)
        folder = FIRST / "model" / task
    rows = [read(f) for f in sorted(folder.glob("*.json"))]
    graphs = [p.template]
    for r in rows[1:]:
        raw = p.edit(graphs[r["base"]], r["action"])
        graphs.append(Diagram(raw) if old else FieldDiagram(raw, p.group))
    if old:
        if not rows[-1]["result"]["passed"]:
            raise ValueError("Need a verified previous repair")
        targets = [key_of(p, graphs[-1])]
    else:
        # Only evaluation labels may access accepted alternatives from the stress enumeration.
        targets = [item["fields"] for item in read(BASE/"pressure"/(task+".json"))["versions"]
                   if item["validation"]["passed"]]
    for row in rows[1:]:
        parent = graphs[row["base"]]
        key = key_of(p, parent)
        names = Counter(name for name, _ in key)
        for item in row.get("ranking", []):
            action = item["action"]
            i = list(p.sites).index(action["site"])
            name, polarity = key[i]
            new = action.get("bind", name)
            variant = action.get("variant", polarity)
            after = list(key)
            after[i] = (new, variant)
            x = [item["margin"], int("bind" in action),
                 int(bool(re.search(r"\b"+re.escape(new)+r"\b", p.job["ticket"], re.I))),
                 int(variant == "negated"), int(names[name] > 1), i/max(1, len(key)-1)]
            yield dict(task=task, step=row["round"], action=action, x=x,
                       improves=int(distance(after, targets) < distance(key, targets)))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def forward(weights, x):
    hidden = [tanh(dot(w, x + [1])) for w in weights[:-1]]
    return hidden, dot(weights[-1], hidden + [1])


def step(weights, x, y, rate, clip=None):
    h, z = forward(weights, x)
    error = 1/(1+exp(-min(500, max(-500, z)))) - y
    grad = [[error * w * (1-v*v) * a for a in x+[1]]
            for v, w in zip(h, weights[-1][:-1], strict=True)]
    grad.append([error * a for a in h+[1]])
    norm = sqrt(sum(dot(g, g) for g in grad))
    if clip is not None and norm > clip:
        rate *= clip/norm
    for row, gradients in zip(weights, grad, strict=True):
        for i, g in enumerate(gradients):
            row[i] -= rate*g
    return norm


def measure(samples, weights=None):
    hidden, losses, groups = [], [], defaultdict(list)
    correct = 0
    for item in samples:
        h, z = forward(weights, item["x"]) if weights else ([], item["x"][0])
        y = item["improves"]
        hidden.extend(h)
        losses.append(max(z, 0) - y*z + log1p(exp(-abs(z))))
        correct += (z >= 0) == y
        groups[item["task"], item["step"]].append((z, y))
    eligible = [v for v in groups.values() if any(y for _, y in v)]
    return dict(loss=round(mean(losses), 7), correct=correct, n=len(samples),
                positive=sum(r["improves"] for r in samples), groups=len(groups),
                eligible=len(eligible), top1=sum(max(v, key=lambda pair: pair[0])[1] for v in eligible),
                saturated=round(sum(abs(v) > .99 for v in hidden)/len(hidden), 7) if hidden else None)


def train(samples, rate, seed, clip=None):
    # Only the old split is passed to optimization. Save checkpoints before evaluation.
    rng = Random(seed)
    weights = [[rng.uniform(-.3, .3) for _ in range(len(FEATURES)+1)] for _ in range(5)]
    weights.append([rng.uniform(-.3, .3) for _ in range(6)])
    snapshots = []
    order = list(range(len(samples)))
    for epoch in range(max(EPOCHS)+1):
        norms = []
        if epoch:
            rng.shuffle(order)
            for i in order:
                norms.append(step(weights, samples[i]["x"], samples[i]["improves"], rate, clip))
        if epoch in EPOCHS:
            snapshots.append(dict(epoch=epoch, mean_grad=round(mean(norms), 7) if norms else None,
                                  peak_grad=round(max(norms), 7) if norms else None, weights=deepcopy(weights)))
    return snapshots


def clipping(train_rows, evaluation):
    result = []
    for seed in SEEDS:
        rows = train(train_rows, 3., seed, clip=.1)
        for snap in rows:
            w = snap["weights"]
            snap.update(train=measure(train_rows, w), test=measure(evaluation, w))
            snap["weights"] = [[round(x, 9) for x in row] for row in w]
        result.append(dict(rate=3., seed=seed, clip=.1, snapshots=rows))
    return result


def study(create=False, folder=OUT):
    train_rows = [row for task in ("latch", "switches", "conveyor") for row in dataset(task, True)]
    trials = [dict(rate=rate, seed=seed, snapshots=train(train_rows, rate, seed))
              for rate in RATES for seed in SEEDS]
    evaluation = [row for task in read(DATA / "jobs.json") for row in dataset(task, False)]
    for trial in trials:
        for snap in trial["snapshots"]:
            w = snap["weights"]
            snap.update(train=measure(train_rows, w), test=measure(evaluation, w))
            snap["weights"] = [[round(x, 9) for x in row] for row in w]
    data = dict(features=FEATURES, train=train_rows, evaluation=evaluation)
    summary = dict(raw_margin=measure(evaluation), runs=[])
    for rate in RATES:
        for epoch in EPOCHS:
            group = [snap for t in trials if t["rate"] == rate for snap in t["snapshots"]
                     if snap["epoch"] == epoch]
            row = dict(rate=rate, epoch=epoch, seeds=len(group))
            for label in ("train", "test"):
                for key in ("loss", "correct", "top1", "saturated"):
                    row[label+"_"+key] = round(mean(s[label][key] for s in group), 6)
            row["test_top1_range"] = [f(s["test"]["top1"] for s in group) for f in (min, max)]
            summary["runs"].append(row)
    clipped = clipping(train_rows, evaluation)
    if create:
        folder.mkdir(parents=True, exist_ok=False)
    for file, content in (("examples.json", data), ("checkpoints.json", trials),
                          ("summary.json", summary), ("clipped.json", clipped)):
        if create:
            write(folder/file, content)
        elif not equal(read(folder/file), content):
            raise ValueError("Changed ranker training " + file)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--folder", type=Path, default=OUT)
    args = parser.parse_args()
    result = study(args.create, args.folder)
    print(result["raw_margin"])
    for line in result["runs"]:
        if line["epoch"] in (1, 64):
            print(line)
