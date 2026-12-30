"""Run the locked policy or recompute every stored decision, byte and feedback item."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from plcbench.experiment import fingerprint, policy
from plcbench.ldagent import RANKING, checksums, episode, patch
from plcbench.ldcheck import compare
from plcbench.logic import equal
from plcbench.transfer import DATA, Trial
from plcbench.workspace import ROOT, read, sha, write
from scripts.intake import isolation, locked

BASE = ROOT / "evidence/20-intake"
FIRST = ROOT / "evidence/21-blind"


def intake():
    cfg = locked()
    if isolation() != read(BASE / "isolation.json"):
        raise ValueError("Changed sample")
    rows = {}
    for k in read(DATA / "jobs.json"):
        p = Trial(k)
        g = p.template
        rows[k] = dict(original=compare(p.name, g, False), initial=compare(p.name, g),
                       inputs=g.inputs, state=g.state, inferred=g.inferred)
        if not rows[k]["original"]["passed"] or rows[k]["initial"]["passed"]:
            raise ValueError(k)
    if not equal(rows, read(BASE / "baseline.json")):
        raise ValueError("Changed baseline")
    return cfg


def settings(cfg, kind):
    return dict(mode=cfg["mode"], budget=cfg["budget"],
                policy=cfg["policy" if kind == "model" else "control"],
                tickets=fingerprint(read(DATA / "jobs.json")), sources=fingerprint(read(DATA / "sources.json")))


def validate_file(path, data, replay):
    if replay:
        if not equal(read(path), data):
            raise ValueError("Record mismatch: " + str(path))
    else:
        write(path, data)


def record(sub, p, row, graph, replay):
    stem = f"{row['round']:02d}"
    validate_file(sub / (stem + ".json"), row, replay)
    if row["round"]:
        buf = patch(p.original, graph.render()).encode()
        location = sub / (stem + ".patch")
        if replay:
            if buf != location.read_bytes():
                raise ValueError("Changed patch")
        else:
            location.write_bytes(buf)


def measure(rows, summary):
    decisions = [item["decision"] for r in rows[1:] for item in r.get("ranking", [r])]
    return dict(**summary, tokens=sum(d.get("input_tokens", 0) for d in decisions),
                forced=sum("logits" not in d for d in decisions),
                validation_transitions=sum(r["result"]["transitions"] for r in rows[1:]))


def run_one(folder, kind, cfg, model=None, replay=True, collector=None):
    dest = folder / kind
    if not replay:
        dest.mkdir(parents=True, exist_ok=False)
    elif not equal(checksums(dest), read(dest / "hashes.json")):
        raise ValueError("Trial changed")
    options = settings(cfg, kind)
    validate_file(dest / "config.json", options, replay)
    summary = {}
    expected = {"config.json", "summary.json", "timing.json"}
    timing = {}
    for task in read(DATA / "jobs.json"):
        sub = dest / task
        if replay:
            saved = [read(f) for f in sorted(sub.glob("*.json"))]
            decisions = [item["decision"] for row in saved[1:] for item in row.get("ranking", [row])]
        else:
            sub.mkdir()
            decisions = None
        project = Trial(task)
        intervals = []
        last = perf_counter()

        def checkpoint(row, graph):
            nonlocal last
            record(sub, project, row, graph, replay)
            now = perf_counter()
            intervals.append(round(now-last, 6))
            last = now

        with TemporaryDirectory() as tmp:
            rows, graphs, info = episode(project, Path(tmp) / "project", options, model, decisions, checkpoint)
        if replay and not equal(rows, saved):
            raise ValueError("Replay mismatch")
        for i, graph in enumerate(graphs):
            expected.add(f"{task}/{i:02d}.json")
            if i:
                expected.add(f"{task}/{i:02d}.patch")
            if collector is not None:
                collector[f"{kind}/{task}/{i:02d}"] = (project.group, graph)
        summary[task] = measure(rows, info)
        timing[task] = intervals
    validate_file(dest / "summary.json", summary, replay)
    if replay:
        times = read(dest / "timing.json")
        if (set(checksums(dest)) != expected or times.keys() != summary.keys() or
                any(len(times[k]) != s["edits"]+1 or not all(0 <= t < 86400 for t in times[k])
                    for k, s in summary.items())):
            raise ValueError("Bad file inventory or timing")
    else:
        write(dest / "timing.json", timing)
        write(dest / "hashes.json", checksums(dest))
    return summary


def verify(folder=FIRST, collector=None):
    cfg = intake()
    return {k: run_one(folder, k, cfg, collector=collector) for k in ("model", "first")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    if args.run:
        cfg = intake()
        model, info = policy(args.model)
        if not equal(dict(info, decoding=RANKING), cfg["policy"]):
            raise ValueError("Model environment differs from lock")
        args.run.mkdir(parents=True, exist_ok=False)
        run_one(args.run, "model", cfg, model, replay=False)
        run_one(args.run, "first", cfg, replay=False)
    for kind, data in verify(args.run or FIRST).items():
        print(kind, {k: (s["status"], s["edits"]) for k, s in data.items()})


if __name__ == "__main__":
    main()
