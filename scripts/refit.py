"""Full replays and paired ablations, isolated from stress-table and blind outcome data."""
import argparse
from pathlib import Path

from plcbench.experiment import policy
from plcbench.ldagent import checksums, RANKING
from plcbench.logic import equal
from plcbench.refit import refit
from plcbench.transfer import DATA, Trial
from plcbench.workspace import ROOT, read, write
from scripts.holdout import intake, record, settings, validate_file

RESULTS = ROOT / "evidence/23-refit"
VARIANTS = {
    "joint": ("model", True, True),
    "first": ("first", True, True),
    "individual": ("model", False, True),
    "no-preview": ("model", True, False),
}


def condition(root, label, cfg, model=None, replay=True, collector=None, balance=False, treatment=None):
    folder = root / label
    kind, grouped, preview = VARIANTS[label]
    options = dict(settings(cfg, kind), mode="refit", grouped=grouped, preview=preview)
    if balance:
        options["balance"] = True
    if treatment is not None:
        options["treatment"] = treatment
    if not replay:
        folder.mkdir(parents=True, exist_ok=False)
    elif not equal(read(folder/"hashes.json"), checksums(folder)):
        raise ValueError("Changed regression evidence")
    validate_file(folder/"config.json", options, replay)
    summary = {}
    for task in read(DATA / "jobs.json"):
        project = Trial(task)
        sub = folder / task
        if replay:
            saved = [read(p) for p in sorted(sub.glob("*.json"))]
            recorded = [d["decision"] for row in saved[1:] for d in row["ranking"]]
        else:
            sub.mkdir()
            recorded = None

        def checkpoint(row, g):
            record(sub, project, row, g, replay)

        rows, graphs, summary[task] = refit(project, options, model, recorded, checkpoint)
        if replay and (not equal(rows, saved) or len(list(sub.iterdir())) != 2*len(rows)-1):
            raise ValueError("Regression diverged")
        if collector is not None:
            for i, graph in enumerate(graphs):
                prefix = "balanced" if balance else "refit"
                collector[f"{prefix}/{label}/{task}/{i:02d}"] = (project.group, graph)
    validate_file(folder / "summary.json", summary, replay)
    if not replay:
        write(folder / "hashes.json", checksums(folder))
    return summary


def check(root=RESULTS, model_path=None, collector=None, balance=False):
    cfg = intake()
    result = {}
    if model_path:
        model, meta = policy(model_path)
        if not equal(dict(meta, decoding=RANKING), cfg["policy"]):
            raise ValueError("Model mismatch")
    for label in VARIANTS:
        if model_path:
            condition(root, label, cfg, model, False, balance=balance)
        result[label] = condition(root, label, cfg, collector=collector, balance=balance)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--balance", action="store_true")
    args = parser.parse_args()
    default = ROOT / "evidence/24-balanced" if args.balance else RESULTS
    for name, data in check(args.root or default, args.model, balance=args.balance).items():
        print(name, {k: (v["status"], v["edits"]) for k, v in data.items()})
