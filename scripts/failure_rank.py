"""Paired logistic ranking with and without negatives from actual failed writes."""
import argparse
from collections import defaultdict
import gzip
import json
from math import exp, log1p
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from plcbench.feedback import hypotheses
from plcbench.repair_xml import options, predict
from plcbench.slices import reload_feed
from plcbench.workspace import ROOT, read, sha, write
from scripts.build_feeds import OUT, load

DEST = ROOT / "evidence/35-ranking"
EVAL = {"jjv432", "solarfiretech", "fatiwk123"}


def corpus():
    ts = read(OUT / "tasks.json")
    test = [t for t in ts if t["file"].split("/")[0] in EVAL]
    templates = {t["template"] for t in test}
    train = {t["id"] for t in ts if t["file"].split("/")[0] not in EVAL and t["template"] not in templates}
    with gzip.open(ROOT/"evidence/33-compare/controls/traces.jsonl.gz", "rt") as stream:
        examples = defaultdict(set)
        visible = {}
        for line in stream:
            r = json.loads(line)
            if not r["feedback"]:
                continue
            code = r["id"]
            visible[code] = r["events"][0]["observation"]
            if code in train:
                for e in r["events"]:
                    if "version" in e:
                        examples[code, e["status"]].add(tuple(e["sites"]))
    pairs = {}
    for code in sorted(train):
        success = sorted(examples[code, "verified"])
        failed = sorted(examples[code, "failed"])
        if success and failed:
            pairs[code] = [list(success[0]), [list(x) for x in failed]]
    return test, visible, pairs, train


def features(obs, edits):
    vector, y = obs["tests"][0]
    paths, sites = obs["paths"], obs["sites"]
    n = len(sites)
    ids = {sites[i][0] for i in edits}
    sat = [(vector[j] == "1") ^ neg ^ (i in edits) for i, (j, neg) in enumerate(sites)]
    return [float(predict(obs, edits, vector) == y), len(edits)/n, len(ids)/n,
            sum(sites[i][1] for i in edits)/n, sum(sat)/n,
            sum(all(sat[i] for i in p) for p in paths)/len(paths),
            sum(any(i in edits for i in p) for p in paths)/len(paths),
            float(all((j in ids) == (i in edits) for i, (j, _) in enumerate(sites))),
            sum(i+1 for i in edits)/n**2, len(edits)*y/n]


def score(weights, x):
    return sum(a*b for a, b in zip(weights, x, strict=True))


def fit(inputs, pairs, seed, failures):
    rng = random.Random(seed)
    weights = [0.] * 10
    candidates = {k: [a for a in options(inputs[k]) if a != pos] for k, (pos, _) in pairs.items()}
    history = []
    keys = sorted(pairs)
    for epoch in range(32):
        loss = 0.
        rng.shuffle(keys)
        for code in keys:
            pos, negative = pairs[code]
            choices = sorted(negative) if failures else candidates[code]
            other = choices[int(rng.random()*len(choices))]
            x = [a-b for a, b in zip(features(inputs[code], pos), features(inputs[code], other))]
            margin = score(weights, x)
            loss += log1p(exp(-margin))
            for j, z in enumerate(x):
                weights[j] += 0.15*z/(1+exp(margin))
        history.append(round(loss/len(keys), 8))
    return [round(w, 8) for w in weights], history


def experiment():
    test, inputs, pairs, train = corpus()
    runs = {"rule": dict(weights=None)}
    for seed in range(5):
        for label in ("success", "failure"):
            weights, loss = fit(inputs, pairs, seed, label == "failure")
            runs[f"{label}-{seed}"] = dict(weights=weights, loss=loss)
    rows, changes = [], {}
    with TemporaryDirectory() as td:
        for task in test:
            raw, feed = load(task)
            obs = inputs[task["id"]]
            allowed = hypotheses(obs)
            values = {tuple(a): features(obs, a) for a in allowed}
            # Selection sees only the initial observation. Reuse identical writes within a task.
            trial = dict(id=task["id"], choices={}, versions=[])
            for name, run in runs.items():
                w = run["weights"]
                pick = allowed[0] if w is None else max(allowed, key=lambda a: score(w, values[tuple(a)]))
                trial["choices"][name] = pick
            for sites in sorted({tuple(a) for a in trial["choices"].values()}):
                dest = Path(td) / "candidate.xml"
                dest.write_bytes(feed.render(raw, sites))
                buf = dest.read_bytes()
                new = reload_feed(buf, task)
                if new.render(buf, sites) != raw:
                    raise ValueError("Unauthorized field")
                outputs = [new.wires(v) for v in new.vectors()]
                bad = [v for v, a, b in zip(new.vectors(), outputs, task["target"]) if a != b]
                trial["versions"].append(dict(sites=list(sites), sha256=sha(buf),
                                              first_error=bad[0] if bad else None, outputs=outputs))
            rows.append(trial)
    for name, run in runs.items():
        run["passed"] = [r["id"] for r in rows if any(v["sites"] == r["choices"][name]
                           and v["first_error"] is None for v in r["versions"])]
    for seed in range(5):
        a, b = [set(runs[f"{x}-{seed}"]["passed"]) for x in ("success", "failure")]
        changes[str(seed)] = dict(gained=sorted(b-a), lost=sorted(a-b))
    return dict(training=sorted(train), pairs=pairs, runs=runs, changes=changes, cases=rows)


def check(save=False):
    report = experiment()
    if save:
        write(DEST/"report.json", report)
    if report != read(DEST/"report.json"):
        raise ValueError("Ranking comparison drift")
    print("Train, usable, evaluation:", len(report["training"]), len(report["pairs"]), len(report["cases"]))
    print({k: len(r["passed"]) for k, r in report["runs"].items()})
    print([(len(r["gained"]), len(r["lost"])) for r in report["changes"].values()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    check(parser.parse_args().save)
