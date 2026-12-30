"""Compare widening the test neighborhood with allowing a bounded joint polarity edit."""
import argparse
from pathlib import Path
from plcbench.experiment import policy
from plcbench.ldagent import RANKING
from plcbench.logic import equal
from plcbench.transfer import DATA
from plcbench.workspace import ROOT, read, write
from scripts.holdout import intake
from scripts.order_stress import paths
from scripts.refit import condition

RESULTS = ROOT/"evidence/28-interaction"


def check(root=RESULTS, model_dir=None):
    cfg = intake()
    if model_dir:
        model, info = policy(model_dir)
        if not equal(dict(info, decoding=RANKING), cfg["policy"]):
            raise ValueError("Different model")
    native = read(ROOT/"evidence/26-native/summary.json")["files"]
    outcomes = {}
    for change in ("paired", "radius2"):
        folder = root/change
        results = {}
        for label in ("joint", "first"):
            if model_dir:
                condition(folder, label, cfg, model, False, balance=True, treatment=change)
            snapshots = {}
            results[label] = condition(folder, label, cfg, collector=snapshots, balance=True, treatment=change)
            for record in (folder/label).glob("*/*.json"):
                if read(record)["sha256"] not in native:
                    raise ValueError("Unverified version")
        stress = {k:paths(k, native, change, folder) for k in read(DATA/"jobs.json")}
        if model_dir:
            write(folder/"order.json", stress)
        elif not equal(stress, read(folder/"order.json")):
            raise ValueError("Stress results differ")
        outcomes[change] = dict(random={k:v["successes"] for k,v in stress.items()},
                                reverse={k:v["trials"][1]["solved"] for k,v in stress.items()},
                                results=results)
    return outcomes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--root", type=Path, default=RESULTS)
    args = parser.parse_args()
    for name, row in check(args.root, args.model).items():
        print(name, row["random"], row["reverse"])
