"""Verify the model decisions and cross-check patches against compiled or independent transitions."""
import argparse
import json
from pathlib import Path

from plcbench.crosscheck import validate_repairs
from plcbench.experiment import cases, read_rows
from plcbench.repair import check_repairs
from scripts.check_discovery import SOURCE


def check(folder, source=SOURCE / "feedback"):
    summary = check_repairs(source, folder)
    tasks = cases()
    details = []
    for row in read_rows(folder):
        proof = validate_repairs(row, tasks[row["id"]][2])
        details.append(dict(id=row["id"], split=row["split"], rounds=len(row["attempts"]),
                            status=row["status"], proof=proof,
                            mapping=row["artifact"]["mapping"] if proof else None))
    return dict(summary=summary, independent=details)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    print(json.dumps(check(args.folder), sort_keys=True, indent=2))
