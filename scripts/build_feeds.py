"""Generate and independently re-read feasible offline PLCopen edit tasks."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory

from plcbench.slices import certify, generate, reload_feed
from plcbench.workspace import ROOT, read, sha, write

DATA = ROOT / "fixtures/feeds"
OUT = ROOT / "evidence/31-corpus"


def materialize(source, output):
    files = read(source / "sources.json")
    pool, report, excluded = defaultdict(list), {}, {}
    seen = set()
    for path, item in sorted(files.items()):
        src = source / path
        raw = src.read_bytes()
        blob = sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
        if (blob != item["blob"] or sha(raw) != item["sha256"] or blob in seen or
                sha((src.parent / "LICENSE").read_bytes()) != item["license_digest"]):
            raise ValueError("Source or license mismatch: " + path)
        seen.add(blob)
        excluded[path] = []
        for task, feed, edits in generate(raw, excluded[path]):
            task["file"] = path
            pool[item["repository"]].append((task, feed, edits))

    tasks = []
    for repo, rows in sorted(pool.items()):
        # One copy per repository, template and target. Round robin across templates.
        unique, freq, ranked = set(), Counter(), []
        for row in sorted(rows, key=lambda r: r[0]["id"]):
            key = (row[0]["template"], tuple(row[0]["target"]))
            if key in unique:
                continue
            unique.add(key)
            ranked.append((freq[key[0]], row[0]["id"], row))
            freq[key[0]] += 1
        chosen = sorted(ranked)[:32]
        for _, _, (task, feed, edits) in chosen:
            raw = (source / task["file"]).read_bytes()
            task["witness_sha256"] = certify(raw, task, feed, edits)
            task["signals"] = len(feed.signals)
            task["contacts"] = len(feed.sites)
            tasks.append(task)
        report[repo] = dict(generated=len(rows), distinct=len(unique), kept=len(chosen))
    if len({t["id"] for t in tasks}) != len(tasks):
        raise ValueError("Duplicate task id")
    summary = dict(by_repository=report, repositories=len(report), files=len(files), kept=len(tasks),
                   templates=len({t["template"] for t in tasks}),
                   distinct_template_targets=len({(t["template"], tuple(t["target"])) for t in tasks}),
                   excluded=sum(map(len, excluded.values())))
    output.mkdir(parents=True, exist_ok=True)
    write(output / "tasks.json", tasks)
    write(output / "excluded.json", excluded)
    write(output / "summary.json", summary)
    return summary


def check(source=DATA, output=OUT):
    with TemporaryDirectory() as td:
        tmp = Path(td)
        summary = materialize(source, tmp)
        for f in tmp.iterdir():
            if f.read_bytes() != (output / f.name).read_bytes():
                raise ValueError("Drift: " + f.name)
        return summary


def load(task, source=DATA):
    raw = (source / task["file"]).read_bytes()
    if sha(raw) != task["source"]:
        raise ValueError("Source mismatch")
    return raw, reload_feed(raw, task)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    if args.save:
        materialize(args.data, args.out)
    print(check(args.data, args.out))
