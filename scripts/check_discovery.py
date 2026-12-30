"""Replay each full exploration and check concrete scans on a second simulator."""
from pathlib import Path
import json

from plcbench.crosscheck import validate_trace
from plcbench.discover import check_run
from plcbench.experiment import cases, read_rows

SOURCE = Path(__file__).resolve().parents[1] / "evidence/07-discovery"


def check():
    tasks = cases()
    result = {}
    for name in ("blind", "feedback", "first"):
        folder = SOURCE / name
        metrics = check_run(folder)
        rows = read_rows(folder)
        count = sum(validate_trace(r, tasks[r["id"]][2]) for r in rows)
        if count != sum(m["steps"] for m in metrics.values()):
            raise ValueError("Partial trace validation")
        result[name] = dict(crosschecked_steps=count, metrics=metrics)
    return result


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, sort_keys=True))
