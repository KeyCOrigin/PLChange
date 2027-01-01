"""Shared archive access, metrics and reproducible evidence for offline diagnostics."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile

from ..core.data import ARCHIVE, ARCHIVE_SHA, dump, sha


def archive(name):
    if sha(ARCHIVE.read_bytes()) != ARCHIVE_SHA:
        raise ValueError("Unrecognized v1 archive")
    with ZipFile(ARCHIVE) as z:
        rows = list(map(json.loads, z.read(f"PLChange-Bench-v1/{name}.jsonl").splitlines()))
    if len(set(r["id"] for r in rows)) != len(rows):
        raise ValueError("Duplicate archive row")
    return rows


def ratio(a, b):
    return a / b if b else None


def metrics(pairs):
    """T2 risk metrics exclude true rejections. Accuracy covers all rows."""
    c = Counter(pairs)
    n = sum(c.values())
    correct = sum(v for (y, p), v in c.items() if y == p)
    pos = sum(v for (y, p), v in c.items() if y == "risk")
    neg = sum(v for (y, p), v in c.items() if y == "preserved")
    tp, fp = c["risk", "risk"], c["preserved", "risk"]
    tn = c["preserved", "preserved"]
    return dict(n=n, correct=correct, accuracy=ratio(correct, n), risk=pos,
                tp=tp, fn=pos - tp, fp=fp, tn=tn, rejected=n - pos - neg,
                precision=ratio(tp, tp + fp), recall=ratio(tp, pos),
                f1=ratio(2 * tp, tp + fp + pos),
                balanced=(tp / pos + tn / neg) / 2 if pos and neg else None,
                confusion={f"{a}/{b}": count for (a, b), count in c.items()})


def grouped(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    return dict(sorted(groups.items()))


def scores(rows):
    return {m: metrics((r["label"], r["pred"][m]) for r in rows)
            for m in rows[0]["pred"]} if rows else {}


def transition(rows, a, b):
    names = {(True, True): "both_correct", (False, False): "both_wrong",
             (True, False): "lost", (False, True): "gained"}
    return dict(Counter(names[r["pred"][a] == r["label"], r["pred"][b] == r["label"]]
                        for r in rows))


def delay(row):
    n = row["earliest"]
    return "none" if not n else "1" if n == 1 else "2-6" if n <= 6 else "7-32" if n <= 32 else "33+"


def jsonl(path, rows):
    raw = "".join(dump(row) + "\n" for row in rows).encode()
    if path.suffix == ".gz":
        with path.open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as stream:
            stream.write(raw)
    else:
        path.write_bytes(raw)


def read_rows(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as f:
        return list(map(json.loads, f))


def digest(path):
    raw = path.read_bytes()
    return sha(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def command(run, doc):
    parser = argparse.ArgumentParser(description=doc)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="New output directory")
    target.add_argument("--check", type=Path, help="Recompute and verify archived outputs")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out = args.out or Path(tmp) / "new"
        out.mkdir(parents=True, exist_ok=False)
        summary = run(out)
        (out / "summary.json").write_text(dump(summary) + "\n", encoding="utf-8")
        manifest = {p.name: digest(p) for p in sorted(out.iterdir())}
        (out / "digests.json").write_text(dump(manifest) + "\n", encoding="utf-8")
        if args.check:
            for name in [*manifest, "digests.json"]:
                if digest(args.check / name) != digest(out / name):
                    raise ValueError(f"Reproduction mismatch in {name}")
        print(dump(dict(mode="checked" if args.check else "created", files=len(manifest),
                        sha256=digest(out / "digests.json"))))
