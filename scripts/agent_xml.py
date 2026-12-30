"""Run/replay registered XML repair sessions. Replays never use network or weights."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path

from plcbench.repair_xml import execute
from plcbench.router import MODELS, Router
from plcbench.workspace import read, write, ROOT, sha
from scripts.build_feeds import load, OUT, DATA

LEDGER = ROOT / ".plchange-evidence/router-v1"


def summarize(rows):
    api = [e["api"] for row in rows for e in row["events"] if "api" in e]
    return dict(tasks=len(rows), passed=sum(r["status"] == "verified" for r in rows),
                writes=sum(r["writes"] for r in rows), probes=sum(r["probes"] for r in rows),
                backtracks=sum("base" in e["action"] and e["action"]["base"] < e["version"]-1
                               for r in rows for e in r["events"] if "version" in e),
                attempts=dict(Counter(e["status"] for r in rows for e in r["events"])),
                calls=len(api), input=sum(a.get("input", 0) for a in api),
                output=sum(a.get("output", 0) for a in api), ms=sum(a["ms"] for a in api),
                cost=str(sum(Decimal(str(a.get("cost", 0))) for a in api)),
                unknown_cost=sum("cost" not in a for a in api))


def run(folder, live=False, cap=None, data=DATA, catalog=OUT, chooser=None):
    cfg = read(folder / "design.json")
    tasks = {r["id"]: r for r in read(catalog / "tasks.json")}
    reports = {}
    if len(set(cfg["tasks"])) != len(cfg["tasks"]):
        raise ValueError("Duplicate tasks")
    router = Router(LEDGER, cap) if live and any(p.split("-")[0] in MODELS for p in cfg["policies"]) else None
    for fb in cfg["feedback"]:
        for policy in cfg["policies"]:
            key = policy + ("-feedback" if fb else "-binary")
            directory = folder / key
            if live:
                directory.mkdir(exist_ok=True)
            rows = []
            for code in cfg["tasks"]:
                task = tasks[code]
                raw, _ = load(task, data)
                path = directory / (code + ".json")
                kwargs = dict(feedback=fb, seed=cfg["seed"], trial=cfg["cohort"], router=router,
                              chooser=chooser if policy.startswith("local") else None)
                if not path.exists() and live:
                    row = execute(raw, task, policy, **kwargs)
                    write(path, row)
                row = execute(raw, task, policy, **kwargs, recorded=read(path))
                rows.append(row)
                if live and policy.split("-")[0] in MODELS:
                    print(key, code, row["status"], row["writes"], row["probes"], flush=True)
            reports[key] = summarize(rows)
            print(key, reports[key], flush=True)
    path = folder / "summary.json"
    if live:
        write(path, reports)
    if read(path) != reports:
        raise ValueError("Metrics drift")
    return reports


def export(folder, key, code, dest, data=DATA, catalog=OUT):
    """Recreate every failed and successful project XML from cumulative edits."""
    t = next(r for r in read(catalog / "tasks.json") if r["id"] == code)
    raw, feed = load(t, data)
    row = read(folder / key / (code + ".json"))
    execute(raw, t, row["policy"], feedback=row["feedback"], seed=row["seed"], recorded=row)
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "v0.xml").write_bytes(raw)
    for event in row["events"]:
        if "version" in event:
            buf = feed.render(raw, event["sites"])
            if sha(buf) != event["sha256"]:
                raise ValueError("Invalid recorded edit")
            (dest / f"v{event['version']}.xml").write_bytes(buf)
    (dest / "LICENSE").write_bytes((data / t["file"]).with_name("LICENSE").read_bytes())
    write(dest / "trace.json", row)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--execute", action="store_true")
    p.add_argument("--usd", type=Decimal)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--catalog", type=Path, default=OUT)
    p.add_argument("--export", nargs=3, metavar=("GROUP", "TASK", "DEST"))
    args = p.parse_args()
    if args.export:
        key, code, dest = args.export
        export(args.folder, key, code, Path(dest), args.data, args.catalog)
    else:
        run(args.folder, args.execute, args.usd, args.data, args.catalog)
