"""Export and retest accepted one-time mappings in fresh offline simulators."""
import argparse
from pathlib import Path
import re

from .crosscheck import backend, secondary_closure
from .experiment import cases, fingerprint, read_rows
from .logic import equal
from .migration import Checker
from .repair import check_repairs
from .workspace import dump, read, write


def retest(case, artifact):
    key, split, version, job = case
    if (artifact["format"] != "simultaneous-switch-v1" or version != artifact["task"]
            or set(artifact) != {"task", "mapping", "format", "original_witness"}):
        raise ValueError("Patch has a different task or format")
    result = Checker(job, "boolean").test(artifact["mapping"], [])
    if result["status"] != "verified":
        raise ValueError(f"Patch still fails on {result['counterexample']}")
    scan = backend(key, job, split)
    if scan is not None:
        alternate = secondary_closure(scan, job, artifact["mapping"])
        if alternate is None or any(result[k] != v for k, v in alternate.items()):
            raise ValueError("Patch disagrees with secondary backend")
    return {**result, "secondary": scan is not None}


def process(source, repairs, dest, package=None, check=False):
    check_repairs(source, repairs, package)
    tasks = cases(package)
    seeds = {r["id"]: r["witness"] for r in read_rows(source)}
    if not check:
        dest.mkdir(parents=True, exist_ok=False)
    index = []
    for row in read_rows(repairs):
        if row["artifact"] is None:
            continue
        key, artifact = row["id"], row["artifact"]
        if artifact["original_witness"] != fingerprint(seeds[key]):
            raise ValueError("Original witness differs")
        label = key if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key) else fingerprint(key)
        filename = label + ".json"
        file = dest / filename
        if not check:
            write(file, artifact)
        patch = read(file)
        if not equal(artifact, patch):
            raise ValueError("Exported mapping differs from accepted artifact")
        proof = retest((key, *tasks[key]), patch)
        index.append(dict(id=key, file=filename, canonical_sha256=fingerprint(patch), proof=proof))
    if not check:
        write(dest / "manifest.json", index)
    if (not equal(index, read(dest / "manifest.json")) or
            {p.name for p in dest.iterdir()} != {"manifest.json", *(r["file"] for r in index)}):
        raise ValueError("Incorrect exported file set")
    return dict(reopened=len(index), secondary=sum(r["proof"]["secondary"] for r in index))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("repairs", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--package", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    print(dump(process(args.source, args.repairs, args.dest, args.package, args.check)))
