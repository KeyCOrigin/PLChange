"""Directly replay both possible histories behind each ambiguous v1 output trace."""
from ..audit.common import archive, command, jsonl, read_rows
from ..core.data import ROOT, write
from .capture import build
from .graph import config

SENSORS = ROOT / "evidence/94b-sensors"


def tasks():
    data = {r["id"]: r for r in archive("data/micro")}
    for r in read_rows(ROOT / "evidence/93-unknown/ambiguous.jsonl.gz"):
        rec = r["modes"]["all"]
        if rec["answer"] == "unknown":
            yield data[r["id"]], r["q"], rec["examples"]


def run(out):
    rows = []
    with build() as (rt, info):
        for task, q, examples in tasks():
            for label, item in examples.items():
                history = item["prelude"] + task["prefix"]
                word = examples["risk"]["witness"]
                trace = rt.trace(config(task), history, task["policy"], word)
                rows.append(dict(id=task["id"], label=label, prelude=item["prelude"], suffix=word, **trace))
        write(out / "toolchain.json", info)
    jsonl(out / "traces.jsonl.gz", rows)
    return dict(n=len(rows))


if __name__ == "__main__":
    command(run, __doc__)
