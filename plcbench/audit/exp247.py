"""Seal all algorithmic and acquisition inputs before querying the first transfer repository."""
from ..core.data import ROOT,read,write,sha
from .common import command
from . import exp217

BASE=ROOT/"evidence/247-freeze"


def lock():
    names=set(exp217.lock())
    names.update("plcbench/audit/exp%d.py"%n for n in range(218,252))
    names.update("plcbench/"+f+".py" for f in ("entry","chooser","retention","core/data"))
    names.update("scripts/"+f+".py" for f in ("index_248","objects_248","index_218","trees_203"))
    names.update(("docs/exp247-freeze.md","docs/exp239-protocol.md","evidence/240-history/heads.jsonl",
                  "evidence/244-expanded/source/candidates.jsonl.gz","evidence/218-holdout/index.jsonl.gz",
                  "evidence/218-holdout/trees.jsonl.gz"))
    return {n:sha((ROOT/n).read_bytes()) for n in sorted(names)}


def verify():
    exp217.verify()
    if lock()!=read(BASE/"result/lock.json"):
        raise ValueError("freeze changed")


def run(out):
    exp217.verify()
    values=lock()
    write(out/"lock.json",values)
    return dict(files=len(values),policy=sha((out/"lock.json").read_bytes()))


if __name__=="__main__":
    command(run,__doc__)
