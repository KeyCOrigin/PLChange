"""Reproduce import, reset and the independence checks without API calls."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse

from plcbench.openplc import LD
from plcbench.portable import Package, Program, inventory
from plcbench.transfer import specification
from plcbench.ldcheck import reference
from plcbench.workspace import ROOT, read, sha, write

DATA = ROOT / "fixtures/portable"
OUT = ROOT / "evidence/30-import"


def packages():
    for f in sorted(DATA.glob("*.json")):
        src = next(d for d in [DATA / f.stem, ROOT / "fixtures/transfer" / f.stem / "project",
                               ROOT / "fixtures/openplc" / f.stem / "project"] if d.is_dir())
        yield f.stem, Package(src, read(f))


def run():
    for path, digest in read(OUT / "freeze.json")["files"].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError(f"Frozen module changed: {path}")
    result = {}
    with TemporaryDirectory() as d:
        for name, pack in packages():
            record = pack.inspect()
            dest = Path(d) / name
            pack.reset(dest)
            record["reset"] = inventory(dest) == pack.files
            graph = pack.graph
            record["legacy_checks"] = 0
            if name != "sequence":
                for task, changed in pack.jobs.items():
                    for bits in product((False, True), repeat=len(graph.types)):
                        prev = dict(zip(graph.state, bits))
                        inp = dict(zip(graph.inputs, bits[len(graph.state):]))
                        for flag, fn in [(False, pack.before), (True, changed)]:
                            expected = (specification if "-" in task else reference)(task, prev, inp, flag)
                            if fn(prev, inp) != expected:
                                raise ValueError(f"Legacy mismatch: {task}")
                            record["legacy_checks"] += 1
            failures = {}
            for label, raw, ext in [
                ("invalid_wire_type", pack.raw.replace(b'"type": "contact"', b'"type": "unknown"', 1),
                 pack.spec["external"]), ("missing_external", pack.raw, [])]:
                if label == "missing_external" and not pack.spec["external"]:
                    continue
                try:
                    Program(raw, ext)
                except ValueError as exc:
                    failures[label] = str(exc)
                else:
                    raise ValueError("Negative control passed")
            record["rejected"] = failures
            result[name] = record
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    report = run()
    if p.parse_args().save:
        write(OUT / "checks.json", report)
    if report != read(OUT / "checks.json"):
        raise ValueError("Intake results differ")
    print(len(report), "projects,", sum(len(x["tasks"]) for x in report.values()), "tasks,",
          sum(x["legacy_checks"] for x in report.values()), "legacy comparisons")
