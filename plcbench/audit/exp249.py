"""Apply frozen coverage policy once, blocking historical anonymous programs at every mode."""
import sys
from ..core.data import ROOT
from .common import command,read_rows
from . import exp205,exp219,exp232,exp244,exp247,exp248

BASE=ROOT/"evidence/249-unseen"


def prior():
    keys=exp219.prior()
    for row in exp205.inventory(exp219.BASE):
        keys.update(r["key"] for k in ("cases","conditional","controls") for r in row[k])
    keys.update(r["key"] for r in read_rows(exp232.BASE/"source/new.jsonl.gz"))
    keys.update(r["key"] for r in read_rows(exp244.BASE/"source/candidates.jsonl.gz"))
    return keys


if __name__=="__main__":
    exp247.verify()
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:exp244.collect(out,exp248.projects(),False),__doc__)
    else:
        command(lambda out:exp244.report(out,BASE,prior()),__doc__)
