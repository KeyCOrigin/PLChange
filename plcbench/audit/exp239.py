"""Recount the two historical cohorts and reproduce the earlier three-scan observation effect."""
from collections import Counter
from ..core.data import ROOT,sha
from . import exp169,exp205,exp219,exp236
from .common import command,read_rows,jsonl
from .exp97 import check_native

BASE=ROOT/"evidence/239-baseline"


def run(out):
    rows=[]
    for base in (exp205.BASE,exp219.BASE):
        tasks=exp169.tasks(base)
        for r in exp205.inventory(base):
            v=[t for t in tasks if t["repo"]==r["repo"]]
            rows.append(dict(repo=r["repo"],batch=base.name,keys=[t["key"] for t in v],
                             groups=Counter(t["cohort"] for t in v),
                             unsupported=Counter(t["status"] for t in r["rejected"])))
    assert len({r["repo"].lower() for r in rows})==244
    check_native(exp236.BASE/"result")
    old=read_rows(exp236.BASE/"result/verified.jsonl.gz")
    jsonl(out/"historical.jsonl",rows)
    return dict(repos=len(rows),covered=sum(bool(t["keys"]) for t in rows),
                counts=sum((t["groups"] for t in rows),Counter()),
                earlier_three=Counter(t["decision"].get("method") for t in old if t["hold"]==3),
                preregistered=sha((ROOT/"docs/exp239-protocol.md").read_bytes()))


if __name__=="__main__":
    command(run,__doc__)
