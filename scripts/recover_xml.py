"""Offline counterfactual. Keep the real prefix through the first rejected action."""
from pathlib import Path
import argparse

from plcbench.repair_xml import execute, control
from plcbench.workspace import ROOT, read, write
from scripts.build_feeds import load
from scripts.sealed_xml import BLIND, FILES

OUT = ROOT / "evidence/37-review/recovery.json"


def recover(task, row):
    raw, _ = load(task, FILES)
    execute(raw, task, row["policy"], recorded=row)
    limit = next((e["turn"] for e in row["events"] if e["status"] in
                  ("duplicate_version", "invalid_edit", "invalid_probe", "invalid_action")), None)
    steps = []

    def choose(obs):
        i = len(steps)
        if limit is None or i < limit:
            original = row["events"][i]
            if original["observation"] != obs:
                raise ValueError("Different prefix")
            steps.append("recorded")
            return original["action"]
        steps.append("rule")
        return control(obs, "limit2", None)

    run = execute(raw, task, "counterfactual", chooser=choose)
    return dict(policy=row["policy"], first_invalid=limit, original=row["status"],
                actor=steps, replay=run)


def check(save=False):
    tasks = {r["id"]:r for r in read(BLIND/"tasks.json")}
    result = {}
    for policy in ["qwen-one", "deepseek-one"]:
        records = []
        for code in read(BLIND/"design.json")["tasks"]:
            source = read(BLIND/"runs"/(policy+"-feedback")/(code+".json"))
            records.append(recover(tasks[code], source))
        result[policy] = records
        print(policy, [(r["replay"]["id"][:4], r["first_invalid"], r["original"],
                        r["replay"]["status"]) for r in records])
    if save:
        write(OUT, result)
    if read(OUT) != result:
        raise ValueError("Counterfactual changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    check(parser.parse_args().save)
