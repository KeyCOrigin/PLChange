"""Recheck the pinned upstream release without writing into the source tree."""
import csv
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "PLChange-Exp5D.zip"
SHA = "e3a3bb3ce03fca1bce31cb182fa06d23d8d5a994a3e2b04496901c33dc872fd1"


def check(out):
    if not __debug__ or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Use the pinned Exp5D archive and Python without -O")
    out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as directory, (out / "run.log").open("w") as log:
        def run(*args):
            result = subprocess.check_output([sys.executable, "-B", *args], cwd=work, text=True)
            print("$ python -B", *args, file=log)
            print(result, end="", file=log)
            return result

        print("Python", platform.python_version(), platform.system(), platform.machine(), file=log)
        print("PLChange-Exp5D.zip", SHA, file=log)
        work = ROOT
        run("full/selftest.py")
        with ZipFile(ARCHIVE) as z:
            z.extractall(directory)
        work = Path(directory) / "PLChange-Bench-v1"
        run("build.py")
        run("baseline.py")
        scores = json.loads(run("score.py", "T2", "test", "single_test.jsonl"))
        (out / "metrics.json").write_text(json.dumps(scores, indent=2) + "\n")
        for line in (work / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            if hashlib.sha256((work / name).read_bytes()).hexdigest() != digest:
                raise ValueError(name)
        print("Rebuilt archive checksums passed", file=log)
        gold = {t["id"]: t for t in map(json.loads, (work / "gold/labels.jsonl").read_text().splitlines())}
        wrong = []
        for p in map(json.loads, (work / "single_test.jsonl").read_text().splitlines()):
            y = gold[p["id"]]
            if p["label"] != y["label"]:
                wrong.append(dict(id=p["id"], predicted=p["label"], gold=y["label"],
                                  origin=y["origin"], earliest=y["earliest"]))
        (out / "missed.json").write_text(json.dumps(sorted(wrong, key=lambda x: x["earliest"]), indent=2) + "\n")
        with ZipFile(work / "archive/PLChange-Exp4.zip") as z:
            z.extractall(directory)
        work = Path(directory) / "PLChange"
        run("label.py")
        run("summary.py")
        with (work / "raw.tsv").open() as stream:
            example = next(r for r in csv.DictReader(stream, delimiter="\t")
                           if (r["name"], r["from"], r["prefix"], r["suffix"]) ==
                           ("p067", "0", "1", "0,0,0,0,0,0"))
        (out / "p067.json").write_text(json.dumps(example, indent=2) + "\n")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
