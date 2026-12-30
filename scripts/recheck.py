"""Post-blind, single-factor comparisons on the ten fixed tasks."""
import argparse
from pathlib import Path

from plcbench.experiment import policy
from plcbench.ldagent import RANKING
from plcbench.logic import equal
from plcbench.workspace import ROOT, read, sha, write
from scripts.holdout import FIRST, intake, run_one

BASE = ROOT / "evidence/22-diagnostics"
CONDITIONS = {"long": {"budget": 16}, "without-neighbors": {"mode": "ranked"}}


def confirm_seal():
    for kind, info in read(FIRST / "seal.json")["manifest"].items():
        if sha((FIRST / kind / "hashes.json").read_bytes()) != info["ledger"]:
            raise ValueError("First run changed")


def check(root=BASE, folder=None, collector=None):
    confirm_seal()
    cfg = intake()
    if folder:
        model, info = policy(folder)
        if not equal(dict(info, decoding=RANKING), cfg["policy"]):
            raise ValueError("Inconsistent model")
    output = {}
    for condition, change in CONDITIONS.items():
        sub = root / condition
        options = dict(cfg, **change)
        if folder:
            sub.mkdir(parents=True, exist_ok=False)
        output[condition] = {}
        for kind in ("model", "first"):
            if folder:
                run_one(sub, kind, options, model, replay=False)
            snapshots = {}
            result = run_one(sub, kind, options, collector=snapshots)
            if collector is not None:
                collector.update({f"{condition}/{k}": v for k, v in snapshots.items()})
            output[condition][kind] = result
            if condition == "long":
                for path in (FIRST / kind).glob("*/*"):
                    if path.read_bytes() != (sub / kind / path.parent.name / path.name).read_bytes():
                        raise ValueError("Recomputed prefix differs " + str(path))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--root", type=Path, default=BASE)
    args = parser.parse_args()
    for experiment, data in check(args.root, args.model).items():
        for kind, rows in data.items():
            print(experiment, kind, {k: (r["status"], r["edits"]) for k, r in rows.items()})
