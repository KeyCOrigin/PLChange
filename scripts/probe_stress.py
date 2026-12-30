"""Run and audit the feedback/ablation grid from immutable XML, without an API."""
import argparse
import gzip
import json
from pathlib import Path

from plcbench.repair_xml import execute
from plcbench.workspace import ROOT, dump, read, write
from scripts.build_feeds import OUT, load
from scripts.agent_xml import summarize

BASE = ROOT / "evidence/33-compare"


def archive(directory, create=False):
    """Store raw episodes as one portable gzip stream instead of thousands of files."""
    path = directory / "traces.jsonl.gz"
    tasks = {r["id"]: r for r in read(OUT / "tasks.json")}
    cfg = read(directory / "design.json")
    groups = {}
    rows = []
    if create:
        for fb in cfg["feedback"]:
            for policy in cfg["policies"]:
                key = policy + ("-feedback" if fb else "-binary")
                for code in cfg["tasks"]:
                    rows.append(read(directory / key / (code + ".json")))
        data = "".join(dump(row) + "\n" for row in rows).encode()
        path.write_bytes(gzip.compress(data, mtime=0))
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for fb in cfg["feedback"]:
            for policy in cfg["policies"]:
                key = policy + ("-feedback" if fb else "-binary")
                rows = []
                for code in cfg["tasks"]:
                    task = tasks[code]
                    raw, _ = load(task)
                    rows.append(execute(raw, task, policy, feedback=fb, seed=cfg["seed"],
                                        recorded=json.loads(next(stream))))
                groups[key] = summarize(rows)
        if stream.read():
            raise ValueError("Extra records")
    if read(directory / "summary.json") != groups:
        raise ValueError("Summary mismatch")
    return groups


def sweep(emit=False):
    path = BASE / "stress"
    filename = path / "traces.jsonl.gz"
    runs = {}
    solved = {}
    rows = []
    for cap in range(6):
        group = []
        for task in read(OUT / "tasks.json"):
            raw, _ = load(task)
            row = execute(raw, task, f"limit{cap}")
            rows.append(row)
            group.append(row)
        solved[cap] = {r["id"] for r in group if r["status"] == "verified"}
        runs[str(cap)] = summarize(group)
    for cap in range(6):
        r = runs[str(cap)]
        r.update(recovered=sorted(solved[cap]-solved[5]), regressed=sorted(solved[5]-solved[cap]))
        print(cap, r["passed"], r["probes"], r["writes"], len(r["recovered"]), len(r["regressed"]))
    body = "".join(dump(r)+"\n" for r in rows).encode()
    if emit:
        filename.write_bytes(gzip.compress(body, mtime=0))
        write(path / "summary.json", runs)
    if body != gzip.decompress(filename.read_bytes()) or runs != read(path / "summary.json"):
        raise ValueError("Sweep drift")
    original = read(BASE / "controls/summary.json")["active-feedback"]
    if not original.items() <= runs["5"].items():
        raise ValueError("5-step control mismatch")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    archive(BASE / "controls", args.save)
    sweep(args.save)
