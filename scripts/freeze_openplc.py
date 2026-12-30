"""Offline import from two local Git object stores. Never execute project code."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess

from plcbench.workspace import ROOT, archived, read, sha, write
from plcbench.openplc import FIXTURES

EXERCISES = "Basil-Saad/openplc-ladder-logic-exercises"
REV = "e8527a2bdbf6eb8b9adfcf8ea5c76cf3000bdef5"
SOURCES = {
    "latch": (EXERCISES, REV, "openplc/exercise-03-latching-circuit"),
    "switches": (EXERCISES, REV, "openplc/exercise-07-master-control-switch"),
    "conveyor": ("YanSich/OpenPLC-Conveyor-Automation",
                 "00ea27c68a46ccd9f4e7c15505f276a6f9b8b330", "src"),
}


def freeze(clones, destination):
    destination.mkdir(parents=True, exist_ok=False)
    result = {}
    for name, (repo, rev, folder) in SOURCES.items():
        def git(*args):
            return subprocess.check_output(["git", "-C", clones / repo.split("/")[1], *args])

        files = {}
        tree = git("ls-tree", "-r", rev, "--", folder, "LICENSE").decode().splitlines()
        for item in tree:
            spec, path = item.split("\t")
            mode, kind, blob = spec.split()
            if (mode, kind) != ("100644", "blob"):
                raise ValueError(f"Unexpected upstream entry {path}")
            rel = "LICENSE" if path == "LICENSE" else "project/" + str(Path(path).relative_to(folder))
            target = destination / name / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = git("cat-file", "blob", blob)
            target.write_bytes(raw)
            files[rel] = dict(blob=blob, sha256=sha(raw))
        if "LICENSE" not in files or "project/pous/programs/main.ld" not in files:
            raise ValueError("Missing upstream license or program")
        result[name] = dict(repository=repo, commit=rev, path=folder, license="MIT", files=files)
    write(destination / "sources.json", result)


def check(folder=FIXTURES):
    sources = read(folder / "sources.json")
    with (ROOT / "full/refs.csv").open(encoding="utf-8") as stream:
        refs = list(csv.DictReader(stream))
    repos = {r["repo"].casefold() for r in refs}
    previous = {r[k] for r in refs for k in ("old_blob", "new_blob")}
    packages = archived()
    xml = {sha(p[k]) for p in packages.values() for k in ("old.xml", "new.xml")}
    if sources.keys() != SOURCES.keys():
        raise ValueError("Project list changed")
    for name, (repo, rev, path) in SOURCES.items():
        src = sources[name]
        if (src["repository"], src["commit"], src["path"]) != (repo, rev, path):
            raise ValueError("Revision changed")
        base = folder / name
        files = {p.relative_to(base).as_posix(): sha(p.read_bytes())
                 for p in base.rglob("*") if p.is_file()}
        if files != {k: v["sha256"] for k, v in src["files"].items()}:
            raise ValueError(f"Modified source files in {name}")
        for rel, item in src["files"].items():
            raw = (base / rel).read_bytes()
            obj = f"blob {len(raw)}\0".encode() + raw
            if hashlib.sha1(obj, usedforsecurity=False).hexdigest() != item["blob"]:
                raise ValueError(f"Git blob mismatch for {rel}")
        code = src["files"]["project/pous/programs/main.ld"]
        if repo.casefold() in repos or code["blob"] in previous or code["sha256"] in xml:
            raise ValueError("Source already in history or archive")
    return dict(history_rows=len(refs), history_repositories=sorted(repos),
                archive_tasks=len(packages), archive_unique_xml=len(xml),
                programs={n: s["files"]["project/pous/programs/main.ld"]["sha256"]
                          for n, s in sources.items()}, matches=[], verified_files=sum(
                              len(s["files"]) for s in sources.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clones", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    freeze(args.clones, args.destination)
    print(check(args.destination))
