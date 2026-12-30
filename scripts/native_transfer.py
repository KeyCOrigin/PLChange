"""Compile all task-local combinations including unchosen alternatives, without hardware I/O."""
import argparse
from pathlib import Path

from plcbench.workspace import ROOT, sha, write
from scripts import native_openplc as native
from scripts.pressure import stress

NATIVE = ROOT / "evidence/26-native"


def inventory():
    all_files = {}
    stress(collector=all_files)
    versions, index = {}, {}
    for path, (name, graph) in all_files.items():
        digest = sha(graph.render())
        index[path] = digest
        versions.setdefault(digest, (name, graph))
    return index, versions


def check(index, versions, folder=NATIVE):
    return native.check(versions, index, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("build", "editor", "matiec", "iec2c"):
        parser.add_argument("--" + flag, type=Path)
    args = parser.parse_args()
    index, versions = inventory()
    if args.build:
        if not all((args.editor, args.matiec, args.iec2c)):
            parser.error("Need the pinned editor, matiec and iec2c")
        raw = native.compile_all(versions, args.build, args.editor, args.matiec, args.iec2c)
        write(args.build / "rounds.json", index)
        write(args.build / "summary.json", native.report(versions, index, raw))
    print(check(index, versions, args.build or NATIVE))
