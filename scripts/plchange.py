"""Offline PLCopen workbench. Run with python3 -B -m scripts.plchange --help."""
import argparse
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from plcbench.slices import parse, terminals, extract, generate, reload_feed, certify
from plcbench.workspace import sha, read, write
from scripts.agent_xml import run

EXTRA = "./instances/configurations/configuration/resource/addData/data/pou/actions/action/body/LD"
POLICIES = ["limit2", "rule", "first", "random", "qwen-one", "deepseek-one"]


def project(raw):
    """Expose nested action bodies to the frozen engine without changing original bytes."""
    root, _ = parse(raw)
    if root.findall("./types/pous/pou/body/LD"):
        return raw, False
    nested = root.findall(EXTRA)
    if not nested:
        raise ValueError("No supported POU or nested action ladder")
    view = ET.Element("project")
    pous = ET.SubElement(ET.SubElement(view, "types"), "pous")
    for ld in nested:
        ET.SubElement(ET.SubElement(pous, "pou"), "body").append(deepcopy(ld))
    return ET.tostring(view, encoding="utf-8"), True


def restore(raw, task, edits):
    """Map edits back to source byte offsets and verify both representations."""
    view, nested = project(raw)
    if sha(view) != task["source"]:
        raise ValueError("Mismatched source")
    feed = reload_feed(view, task)
    if not nested:
        return feed.render(raw, edits)
    root, offsets = parse(raw)
    i, terminal = task["ld"], task["terminal"]
    ld = root.findall(EXTRA)[i]
    end, = [e for k, e in terminals(ld) if k == terminal]
    original = extract(ld, offsets, i, terminal, end)
    if original.view() != feed.view():
        raise ValueError("Projection mismatch")
    out = original.render(raw, edits)
    if project(out)[0] != feed.render(view, edits):
        raise ValueError("Non-local edit")
    return out


def stage(src, work):
    if src.is_dir():
        src = src / "plc.xml"
    if src.is_symlink() or not src.is_file() or src.stat().st_size > 2_000_000:
        raise ValueError("Supply one regular PLCopen XML file up to 2 MB")
    raw = src.read_bytes()
    view, nested = project(raw)
    work.mkdir(parents=True, exist_ok=False)
    (work/"original.xml").write_bytes(raw)
    (work/"source.xml").write_bytes(view)
    write(work/"manifest.json", dict(original=sha(raw), view=sha(view), nested=nested))


def inventory(work):
    original = (work/"original.xml").read_bytes()
    if sha(original) != read(work/"manifest.json")["original"]:
        raise ValueError("Original drift")
    view, nested = project(original)
    if (work/"source.xml").read_bytes() != view or read(work/"manifest.json") != dict(
            original=sha(original), view=sha(view), nested=nested):
        raise ValueError("Original or projection drift")
    return original, view


def make(work, count, save=False):
    if not 1 <= count <= 100:
        raise ValueError("Request between 1 and 100 tasks")
    raw, view = inventory(work)
    failures = []
    source = list(generate(view, failures))
    selected, seen = [], set()
    for row, feed, edits in source:
        key = (row["template"], tuple(row["target"]))
        if key in seen:
            continue
        seen.add(key)
        row["file"] = "source.xml"
        row["witness_sha256"] = certify(view, row, feed, edits)
        row["original_candidate"] = sha(restore(raw, row, edits))
        selected.append(row)
        if len(selected) == count:
            break
    summary = dict(requested=count, generated=len(selected), excluded=failures)
    if save:
        if (work/"generation.json").exists():
            raise FileExistsError("Generate into a new workspace")
        write(work/"tasks.json", selected)
        write(work/"generation.json", summary)
    if not selected:
        raise ValueError("No feasible supported task")
    if read(work/"tasks.json") != selected or read(work/"generation.json") != summary:
        raise ValueError("Task drift")
    return selected


def execute(work, agent, live=False, usd=None, export=None):
    if agent not in POLICIES:
        raise ValueError("Unsupported agent")
    if live and agent.endswith("-one") and (usd is None or not usd.is_finite() or usd <= 0):
        raise ValueError("Remote agents require a positive --usd cap")
    tasks = make(work, read(work/"generation.json")["requested"])
    origin, view = inventory(work)
    folder = work/"runs"/agent
    cfg = dict(tasks=[t["id"] for t in tasks], policies=[agent], seed=0,
               feedback=[True], cohort="workbench-"+sha(origin))
    if live and not (folder/"design.json").exists():
        folder.mkdir(parents=True, exist_ok=False)
        write(folder/"design.json", cfg)
    if read(folder/"design.json") != cfg:
        raise ValueError("Run definition drift")
    summary = run(folder, live=live, cap=usd, data=work, catalog=work)
    if export:
        export.mkdir(parents=True, exist_ok=False)
        (export/"original.xml").write_bytes(origin)
        write(export/"summary.json", summary)
        write(export/"manifest.json", read(work/"manifest.json"))
        write(export/"tasks.json", tasks)
    outcomes = []
    for task in tasks:
        trace = read(folder/(agent+"-feedback")/(task["id"]+".json"))
        if export:
            target = export/task["id"]
            target.mkdir()
            write(target/"trace.json", trace)
        for e in trace["events"]:
            if "version" not in e:
                continue
            actual = restore(origin, task, e["sites"])
            if sha(project(actual)[0]) != e["sha256"]:
                raise ValueError("Edited source mismatch")
            outcomes.append(dict(task=task["id"], version=e["version"], status=e["status"],
                                 sha256=sha(actual), edits=e["sites"]))
            if export:
                (target/f"v{e['version']}.xml").write_bytes(actual)
    if export:
        write(export/"artifacts.json", outcomes)
    return outcomes


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    for op in ("import", "generate", "run", "evaluate", "export"):
        sp = sub.add_parser(op)
        if op == "import":
            sp.add_argument("xml", type=Path)
        sp.add_argument("work", type=Path)
        if op == "generate":
            sp.add_argument("--tasks", type=int, default=20)
        if op in ("run", "evaluate", "export"):
            sp.add_argument("--agent", choices=POLICIES, default="limit2")
        if op == "run":
            sp.add_argument("--usd", type=Decimal, help="Required for remote inference. Shared ledger cap.")
        if op == "export":
            sp.add_argument("dest", type=Path)
    args = p.parse_args()
    if args.op == "import":
        stage(args.xml, args.work)
    elif args.op == "generate":
        print(len(make(args.work, args.tasks, save=True)), "distinct feasible tasks")
    else:
        execute(args.work, args.agent, args.op == "run", getattr(args, "usd", None),
                getattr(args, "dest", None))
