"""Rebuild T2 from the pinned v1 XML archive and report offline verification results."""
import argparse
from collections import Counter

from ..core.data import dump
from .logic import Analysis
from .workspace import archived, manifest


def audit(files):
    task = manifest(files)
    engine = Analysis(task["job"])
    if engine.removed:
        return dict(verdict="rejected", removed=engine.removed)
    proof = engine.probe()
    if proof["closed"]:
        return dict(verdict="preserved", proof=proof)
    trace = engine.replay(proof["prefix"], proof["suffix"])
    if trace["first"] is None:
        raise ValueError("Search witness did not replay")
    return dict(verdict="risk", trace=trace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="One T2 task ID, otherwise report counts for all tasks")
    args = parser.parse_args()
    tasks = archived()
    if args.id is not None:
        if args.id not in tasks:
            parser.error("Unknown task ID")
        print(dump(audit(tasks[args.id])))
    else:
        print(dump(Counter(audit(files)["verdict"] for files in tasks.values())))


if __name__ == "__main__":
    main()
