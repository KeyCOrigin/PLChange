"""Build, run, check, and export workspaces. All commands operate locally."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

from .lab import reference
from .model import PROTOCOLS
from .runs import execute, replay
from .workspace import archived, create, dump, materials, read, reset, write


def get_policy(args):
    if args.model:
        from .model import LocalModel
        model = LocalModel(args.model, args.protocol)
        return model, model.config
    return reference, {"kind": "reference", "algorithm": "incremental-bfs-1"}


def suite(args):
    entries = archived()
    ids = args.ids or list(entries)
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Pass distinct task IDs")
    policy, config = get_policy(args)
    root = args.out
    root.mkdir(parents=True, exist_ok=False)
    write(root / "config.json", dict(ids=ids, policy=config, budget=args.budget, attempts=1))
    rows = []
    with TemporaryDirectory() as d, (root / "results.jsonl").open("x", encoding="utf-8") as stream:
        for i, key in enumerate(ids):
            package, out = Path(d) / str(i), root / "runs" / key
            row = dict(id=key, failure=None)
            try:
                task = create(entries[key], package)
                row.update(group=task["source"]["group"], split=task["source"]["split"])
            except (ValueError, KeyError, OSError, ParseError) as error:
                row.update(failure="material", status="failed", error=str(error))
            else:
                try:
                    result = execute(package, out, policy, config, args.budget)
                    row.update(status=result["status"], points=result["points"], steps=result["steps"],
                               verdict=read(out / "report.json").get("verdict"),
                               expected=result["expected"], replayed=True)
                    if result["status"] != "passed":
                        row["failure"] = "agent" if args.model else "reference"
                except (ValueError, RuntimeError, OSError, KeyError) as error:
                    row.update(failure="environment_or_grader", status="failed", error=str(error))
            print(dump(row), file=stream, flush=True)
            rows.append(row)
    summary = dict(total=len(rows), passed=sum(r["status"] == "passed" for r in rows),
                   replayed=sum(r.get("replayed", False) for r in rows),
                   status=Counter(r["status"] for r in rows),
                   failures=Counter(r["failure"] for r in rows if r["failure"]),
                   steps=sum(r.get("steps", 0) for r in rows))
    write(root / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("example", help="export the starting materials only")
    p.add_argument("id")
    p.add_argument("dest", type=Path)
    p = commands.add_parser("pack")
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p = commands.add_parser("reset")
    p.add_argument("package", type=Path)
    p.add_argument("work", type=Path)
    for name in ("run", "replay", "suite"):
        p = commands.add_parser(name)
        if name == "suite":
            p.add_argument("--ids", nargs="+", help="default: all 104 T2 tasks")
        else:
            p.add_argument("package", type=Path)
        p.add_argument("out", type=Path)
        if name != "replay":
            p.add_argument("--budget", type=int, default=12)
            p.add_argument("--model", type=Path, help="local Qwen2.5-0.5B-Instruct snapshot")
            p.add_argument("--protocol", choices=PROTOCOLS, default="open")
    args = parser.parse_args()
    if args.command == "example":
        files = archived()[args.id]
        args.dest.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            (args.dest / name).write_bytes(data)
        return
    if args.command == "pack":
        result = create(materials(args.source), args.dest)
    elif args.command == "reset":
        result = reset(args.package, args.work)
    elif args.command == "run":
        result = execute(args.package, args.out, *get_policy(args), args.budget)
    elif args.command == "replay":
        result = replay(args.package, args.out)
    else:
        result = suite(args)
    print(dump(result))


if __name__ == "__main__":
    main()
