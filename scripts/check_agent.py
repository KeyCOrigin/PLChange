"""Replay the model-steered experiment, including every failure and accounting for missed seeds."""
import argparse
from collections import Counter
import json

from plcbench.crosscheck import validate_trace
from plcbench.discover import check_run
from plcbench.experiment import cases, read_rows
from plcbench.patches import process
from scripts.check_discovery import SOURCE
from scripts.check_repairs import check as check_repairs


def check(discovery_only=False):
    dest = SOURCE.parent / "10-agent"
    traces = dest / "discovery"
    summary = check_run(traces)
    tasks = cases()
    steps = labels = model_branches = input_calls = 0
    selections = Counter()
    for row in read_rows(traces):
        if row["evaluation"] == "risk":
            labels += 1
        steps += validate_trace(row, tasks[row["id"]][2])
        for event, branch, value in zip(row["trace"], row["decisions"][::2], row["decisions"][1::2],
                                        strict=True):
            if event["strategy"] != branch["pick"]:
                raise ValueError("Branch does not match decision")
            if "logits" in branch:
                selections[branch["pick"]] += 1
                model_branches += 1
            input_calls += int("logits" in value)
    metrics = dict(discovery=summary, checked_steps=steps, risk_cases=labels,
                   model_branch_calls=model_branches, model_input_calls=input_calls,
                   choices=selections)
    if not discovery_only:
        metrics["repairs"] = check_repairs(dest / "repair", traces)
        exported = process(traces, dest / "repair", dest / "patches", check=True)
        metrics["verified_end_to_end"] = exported["secondary"]
        if exported["secondary"] != exported["reopened"]:
            raise ValueError("Missing independent check")
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--discovery-only", action="store_true")
    print(json.dumps(check(p.parse_args().discovery_only), indent=2, sort_keys=True))
