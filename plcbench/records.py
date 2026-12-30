"""Pack and check portable JSONL evidence without downloading models."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .runs import replay
from .workspace import archived, create, dump, read, write

PARTS = ("run", "report", "score", "hashes")


def export(source, dest):
    config = read(source / "config.json")
    rows = [json.loads(s) for s in (source / "results.jsonl").read_text().splitlines()]
    if [r["id"] for r in rows] != config["ids"]:
        raise ValueError("Incomplete suite")
    dest.mkdir(exist_ok=False, parents=True)
    write(dest / "config.json", config)
    with (dest / "episodes.jsonl").open("x", encoding="utf-8") as f:
        for row in rows:
            key = row["id"]
            if not row.get("replayed"):
                raise ValueError(f"Unverified run: {key}. Resolve missing materials or execution errors first.")
            folder = source / "runs" / key
            episode = {k: read(folder / (k + ".json")) for k in PARTS}
            episode["trace"] = list(map(json.loads, (folder / "trace.jsonl").read_text().splitlines()))
            print(dump(episode), file=f)
    summary = verify(dest, compare=False)
    write(dest / "summary.json", summary)
    return summary


def verify(folder, compare=True):
    files = archived()
    config = read(folder / "config.json")
    counts, verdicts, terminal, steps = Counter(), Counter(), Counter(), Counter()
    calls = tokens = correct = forced = 0
    ids = []
    with TemporaryDirectory() as d, (folder / "episodes.jsonl").open(encoding="utf-8") as f:
        for i, line in enumerate(f):
            episode = json.loads(line)
            meta = episode["run"]
            key = meta["id"]
            ids.append(key)
            if (meta["policy"] != config["policy"] or meta["budget"] != config["budget"]
                    or meta["attempt"] != 1 or config["attempts"] != 1):
                raise ValueError("Protocol changed")
            task, out = Path(d) / f"p{i}", Path(d) / f"r{i}"
            create(files[key], task)
            out.mkdir()
            for name in PARTS:
                write(out / (name + ".json"), episode[name])
            (out / "trace.jsonl").write_text("".join(dump(r) + "\n" for r in episode["trace"]), encoding="utf-8")
            score = replay(task, out)
            counts[score["status"]] += 1
            truth = score["expected"]
            predicted = episode["report"].get("verdict", "none")
            verdicts[f"{truth} -> {predicted}"] += 1
            terminal[f"{truth} -> {score['status']}"] += 1
            correct += int(score["verdict"])
            for row in episode["trace"]:
                steps[row["tool"]] += 1
                if row["decision"] is not None:
                    calls += 1
                    tokens += row["decision"]["input_tokens"]
                    forced += int(len(row["decision"]["logits"]) == 1)
    if not ids or ids != config["ids"] or len(set(ids)) != len(ids):
        raise ValueError("Unexpected or duplicate tasks")
    summary = dict(total=len(ids), passed=counts["passed"], replayed=len(ids), status=counts,
                   verdict_correct=correct, confusion=verdicts, completion=terminal,
                   tool_counts=steps, model_calls=calls, single_option_calls=forced,
                   input_tokens=tokens, failures=dict(material=0, environment_or_grader=0,
                                                        agent=len(ids) - counts["passed"]))
    if compare and read(folder / "summary.json") != summary:
        raise ValueError("Summary mismatch")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--export-from", type=Path)
    args = parser.parse_args()
    result = export(args.export_from, args.folder) if args.export_from else verify(args.folder)
    print(dump(result))


if __name__ == "__main__":
    main()
