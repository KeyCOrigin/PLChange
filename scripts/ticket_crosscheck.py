"""Exp73. Re-score every checked edit from compiled, anonymous local projections."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

from plcbench.issue_st import parse, same, scan
from scripts.history_native import compile_test, MATIEC
from scripts.ticket_intake import EV, STAGES, workspace, dump, sha, read, write
from scripts.ticket_native import harness, normalized, summarize

OUT = EV/"73-review"/"native"


def unpack(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def pack(path, value):
    path.write_bytes(gzip.compress(dump(value).encode(), mtime=0))


def events():
    for phase in ("65-blind", "68-context", "69-single", "70-repair", "71-transfer", "72-budget"):
        for entry in unpack(EV/phase/"records.json.gz"):
            uid = entry["id"]
            runs = entry.get("runs", {})
            if phase == "69-single":
                uid = "BROTLib--MONETcommon-246"
                runs = {entry["id"]: entry["events"]}
            for arm, history in runs.items():
                for i, e in enumerate(history, 1):
                    if "checked" in e and e.get("result") in ("passed", "failed"):
                        yield uid, [phase[:2], arm, i], e


def project(stream=events, panels=None):
    trials = defaultdict(list)
    for uid, key, event in stream():
        trials[uid].append((key, event))
    data, audit = [], []
    if panels is None:
        panels = [("first", STAGES["first"]), ("transfer", EV/"71-transfer")]
    for split, folder in panels:
        for task in read(folder/"intake.json"):
            if task["reason"] != "admitted":
                continue
            files, old, goals, targets = workspace(task)
            uid = task["id"]
            covered = {}
            for (file, line), goal in goals.items():
                ix = int(file.split(".")[0])
                names = sorted(goal["variables"])
                pins = [goal["variables"][n] for n in names]
                vectors = [[x[n] for n in names] for x, _, _ in goal["rows"]]
                previous = next(s.text for s in scan(old[files[ix]]) if s.line == line)
                def add(kind, value):
                    data.append(dict(split=split, id=uid, file=ix, line=line, kind=kind,
                                     expr=normalized(parse(value), names), output=goal["kind"],
                                     domains=pins, rows=vectors))
                    return len(data)-1
                base = add("before", previous)
                target = add("target", targets[(file, line)])
                variants = {}
                for key, e in trials[uid]:
                    site = (str(e["file"])+".xml", e["line"])
                    active = site if site in goals else next(iter(goals))
                    if active != (file, line):
                        continue
                    if site == active:
                        if e["value"] not in variants:
                            variants[e["value"]] = add(e["result"], e["value"])
                        index = variants[e["value"]]
                    else:
                        index = base
                    audit.append(dict(id=uid, key=key, actual=index, target=target))
                    covered[tuple(key)] = True
            if len(covered) != len(trials[uid]):
                raise ValueError("Unaccounted trial "+uid)
    return dict(blocks=data, trials=audit)


def judge(dataset, raw, stream=events):
    blocks = dataset["blocks"]
    report, failures = summarize(blocks, raw)
    outputs = []
    lines = iter(map(float, raw.splitlines()))
    for b in blocks:
        outputs.append([next(lines) for _ in b["rows"]])
    events_by_key = {(uid, *key): e for uid, key, e in stream()}
    counts = defaultdict(Counter)
    mismatches = []
    for row in dataset["trials"]:
        key = (row["id"], *row["key"])
        event = events_by_key.pop(key)
        got, expected = outputs[row["actual"]], outputs[row["target"]]
        j = next((i for i, (a,b) in enumerate(zip(got,expected,strict=True)) if not same(a,b)), None)
        passed = j is None
        n = len(got) if passed else j+1
        result = "passed" if passed else "failed"
        counts[row["key"][0]][result] += 1
        source = blocks[row["actual"]]
        if source["kind"] == "before":
            counts[row["key"][0]]["other_site"] += 1
        wrong = event["result"] != result or n != event["checked"]
        if not passed and "bad" in event and event["bad"]:
            bad = event["bad"]
            wrong |= (not same(float(bad["observed"]), got[j])
                      or not same(float(bad["expected"]), expected[j])
                      or [v for _,v in sorted(bad["inputs"].items())] != source["rows"][j])
        if wrong:
            mismatches.append(dict(key=list(key), count=n, result=result))
    if events_by_key:
        raise ValueError("Missing checked edits")
    report.update(trials=len(dataset["trials"]), by_phase={k:dict(v) for k,v in counts.items()},
                  decision_differences=mismatches)
    return report, failures


def check(source=False, compiler=None, save=False, *, out=OUT, stream=events, panels=None):
    path, result = out/"blocks.json.gz", out/"outputs.txt.gz"
    sample = project(stream, panels) if source or save else unpack(path)
    if save:
        if not compiler or path.exists():
            raise ValueError("Need compiler and an empty destination")
        out.mkdir(parents=True, exist_ok=True)
        raw, receipt = compile_test(*harness(sample["blocks"])[:2], *compiler)
        pack(path, sample)
        result.write_bytes(gzip.compress(raw, mtime=0))
        write(out/"compiler.json", receipt)
    raw = gzip.decompress(result.read_bytes())
    if compiler and not save:
        compiled, _ = compile_test(*harness(sample["blocks"])[:2], *compiler)
        if compiled != raw:
            raise ValueError("Independent rebuild disagrees")
    report, failures = judge(sample, raw, stream)
    if save:
        write(out/"report.json", report)
        pack(out/"differences.json.gz", failures)
    if (unpack(path) != sample or read(out/"compiler.json")["rev"] != MATIEC
            or read(out/"report.json") != report or failures != unpack(out/"differences.json.gz")):
        raise ValueError("Compiled projections drifted")
    print(len(sample["blocks"]), "projections", report["n"], "scans", len(failures), "differences",
          report["trials"], "edits", len(report["decision_differences"]), "changed decisions")
    if failures or report["decision_differences"]:
        raise ValueError("Review mismatches before using results")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", action="store_true")
    cli.add_argument("--build", nargs=2, type=Path, metavar=("MATIEC","IEC2C"))
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    check(args.source, [p.resolve() for p in args.build] if args.build else None, args.save)
