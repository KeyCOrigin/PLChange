"""Copy licensed project subtrees from local Git objects, without checking out build products."""
from pathlib import Path
import argparse
import csv
import hashlib
import subprocess

from plcbench.openplc import LD
from plcbench.workspace import ROOT, archived, read, sha, write

DATA = ROOT / "fixtures/transfer"
LOCK = ROOT / "evidence/19-freeze/lock.json"
SPS = ("HaithemJebali/sps-kontaktplan-openplc", "f3b8b37d456335efb0edb52a261362213e60812b")
SOURCES = {
    "station": ("Vic-Wele/label-inspection-station", "f1ca63df9298efa8e76d2db057e592b6f08ab94d",
                "plc/station_plc"),
    "garage": ("gigimcc4/PLC-yolo-garagedoor", "2c08ab176bb514fda83af6ca029d6fb3585cfdb3", "."),
    "logic": (*SPS, "projekte/k03_logik"),
    "vote": (*SPS, "projekte/k03_uebungen"),
    "memory": (*SPS, "projekte/k05_selbsthaltung"),
}


def freeze(clones, dest):
    dest.mkdir(parents=True, exist_ok=False)
    sources = {}
    for ident, (repo, rev, folder) in SOURCES.items():
        src = clones / repo.split("/")[1]

        def git(*args):
            return subprocess.check_output(["git", "-C", src, *args])

        files = {}
        for row in git("ls-tree", "-r", rev, "--", folder, "LICENSE").decode().splitlines():
            props, name = row.split("\t")
            mode, kind, blob = props.split()
            rel = Path(name).relative_to(folder) if name != "LICENSE" else Path(name)
            if rel.parts[0] not in ("LICENSE", "devices", "pous", "datatypes", "project.json"):
                continue
            if mode != "100644" or kind != "blob" or ".." in rel.parts:
                raise ValueError(name)
            key = "LICENSE" if name == "LICENSE" else "project/" + rel.as_posix()
            out = dest / ident / key
            buf = git("cat-file", "blob", blob)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(buf)
            files[key] = dict(sha256=sha(buf), blob=blob)
        sources[ident] = dict(repository=repo, commit=rev, root=folder, license="MIT", files=files)
    write(dest / "sources.json", sources)


def isolation(base=DATA):
    old = list(read(ROOT / "fixtures/openplc/sources.json").values())
    with (ROOT / "full/refs.csv").open(encoding="utf-8") as stream:
        refs = list(csv.DictReader(stream))
    repos = {r["repo"].lower() for r in refs} | {x["repository"].lower() for x in old}
    seen = {x["files"]["project/" + str(LD)]["sha256"] for x in old}
    seen.update(sha(item[s]) for item in archived().values() for s in ("old.xml", "new.xml"))
    blobs = {r[s] for r in refs for s in ("old_blob", "new_blob")}
    found = read(base / "sources.json")
    if found.keys() != SOURCES.keys():
        raise ValueError("Corpus changed")
    codes = {}
    for ident, entry in found.items():
        directory = base / ident
        if (entry["repository"], entry["commit"], entry["root"]) != SOURCES[ident]:
            raise ValueError("Source changed")
        if entry["repository"].lower() in repos or not (directory/"LICENSE").read_bytes().startswith(b"MIT License"):
            raise ValueError("Repository overlap or missing license")
        actual = {}
        for f in directory.rglob("*"):
            if f.is_symlink():
                raise ValueError("Symlink in original")
            if f.is_file():
                raw = f.read_bytes()
                blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False)
                actual[f.relative_to(directory).as_posix()] = dict(sha256=sha(raw), blob=blob.hexdigest())
        ld = actual["project/" + str(LD)]
        if (entry["files"] != actual or ld["sha256"] in seen or ld["blob"] in blobs
                or ld["sha256"] in codes.values()):
            raise ValueError("Duplicate or modified project")
        codes[ident] = ld["sha256"]
    return dict(previous_repos=sorted(repos), previous_programs=len(seen), new_programs=codes,
                files=sum(len(x["files"]) for x in found.values()), overlap=[])


def locked():
    cfg = read(LOCK)
    for file, expected in cfg["files"].items():
        if sha((ROOT / "plcbench" / file).read_bytes()) != expected:
            raise ValueError("Frozen policy file changed: " + file)
    return cfg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clones", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    freeze(args.clones, args.output)
    print(isolation(args.output))
