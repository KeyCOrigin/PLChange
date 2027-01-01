"""Freeze extraction, probe generation, pricing, detectors, input selection and transfer protocol."""
from ..core.data import ROOT,sha,read,write
from . import exp173,exp178,exp182
from .common import command

BASE=ROOT/"evidence/217-freeze"


def lock():
    paths=set(exp173.lock())|set(exp178.policy())
    paths.update(str(p.relative_to(ROOT)) for folder in ("networks","verification") for p in (ROOT/"plcbench"/folder).glob("*.py"))
    paths.update("plcbench/audit/exp"+str(k)+".py" for k in range(202,219))
    paths.update(["scripts/index_218.py","scripts/trees_203.py","scripts/objects_203.py","docs/exp217-freeze.md",
                  "plcbench/audit/dual.py","plcbench/audit/common.py","plcbench/audit/exp187.py","plcbench/audit/exp167.py"])
    return {p:sha((ROOT/p).read_bytes()) for p in sorted(paths)}


def verify():
    exp182.verify()
    if read(BASE/"result/lock.json")!=lock():
        raise ValueError("policy drift")


def run(out):
    exp182.verify()
    values=lock()
    write(out/"lock.json",values)
    return dict(files=len(values),policy=sha((out/"lock.json").read_bytes()))


if __name__=="__main__":
    command(run,__doc__)
