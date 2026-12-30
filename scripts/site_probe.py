"""Counterfactual scoring at fixed, observed branch points. No choice affects later inputs."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random

from plcbench.experiment import policy, Decisions
from plcbench.logic import equal
from plcbench.workspace import read, write
from scripts.holdout import FIRST, locked
from scripts.recheck import BASE


def winner(scores):
    return max(range(len(scores)), key=scores.__getitem__)


def experiment(model_dir=None, destination=BASE/"location.json"):
    cfg = locked()["policy"]
    if model_dir:
        model, _ = policy(model_dir)
        recorded = None
    else:
        model = None
        recorded = [s["decision"] for row in read(destination)["collisions"] for s in row["rescored"]]
    decisions = Decisions(cfg, model, recorded)
    result = []
    noise = []
    for file in sorted((FIRST/"model").glob("*/*.json")):
        row = read(file)
        items = row.get("ranking", [])
        if not items:
            continue
        key = str(file.relative_to(FIRST/"model"))
        margins = [s["margin"] for s in items]
        base = winner(margins)
        jitter = {}
        for eps in (0, .001, .01, .05, .1):
            changes = 0
            for seed in range(64):
                rng = Random(f"{key}/{seed}")
                scores = [m + eps * rng.uniform(-1, 1) for m in margins]
                changes += winner(scores) != base
            jitter[str(eps)] = changes
        noise.append(dict(id=key, candidates=len(items),changed=jitter))
        counts = Counter(s["prompt"] for s in items)
        if max(counts.values()) == 1:
            continue
        rescored = []
        for s in items:
            prompt = "Physical contact site " + s["action"]["site"] + ".\n" + s["prompt"]
            decisions.choose(prompt, ["Yes", "No"])
            d = decisions.items[-1]
            rescored.append(dict(site=s["action"]["site"], decision=d,
                                 margin=d["logits"]["Yes"]-d["logits"]["No"]))
        new = [v["margin"] for v in rescored]
        result.append(dict(id=key, original_unique_prompts=len(counts), original_unique_scores=len(set(margins)),
                           new_unique_scores=len(set(new)), old=base, new=winner(new), rescored=rescored))
    data = dict(collisions=result, perturbations=noise, seeds=64,
                flips={e:sum(r["changed"][e] for r in noise) for e in noise[0]["changed"]})
    if model_dir:
        write(destination, data)
    elif not equal(read(destination), data):
        raise ValueError("Counterfactual scoring changed")
    return dict(collisions=len(result), rows=len(noise), changed=sum(r["old"] != r["new"] for r in result),
                flips=data["flips"], calls=len(decisions.items))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    print(experiment(args.model))
