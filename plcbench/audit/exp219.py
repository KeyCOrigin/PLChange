"""Frozen holdout sweep. Remove prior anonymous models before capping cases per repository."""
from ..core.data import ROOT
from . import exp171,exp178,exp188,exp196,exp205,exp217,exp218
from .common import read_rows

BASE=ROOT/"evidence/219-unseen"


def prior():
    keys=set()
    for source in (exp171,exp178,exp188,exp196,exp205):
        for row in read_rows(source.BASE/"source/inventory.jsonl.gz"):
            for k in ("cases","conditional","controls"):
                keys.update(r["key"] for r in row.get(k,[]))
    return keys


if __name__=="__main__":
    exp217.verify()
    exp205.main(BASE,exp218.BASE,prior())
