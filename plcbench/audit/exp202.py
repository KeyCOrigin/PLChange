"""Fixed development denominator and historic rejection census."""
from collections import Counter
from ..core.data import ROOT
from . import exp169,exp178,exp188,exp196
from .common import command,jsonl,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/202-baseline"


def run(out):
    rows=[]
    for src in (exp178.BASE,exp188.BASE):
        check_native(src/"source")
        for r in read_rows(src/"source/inventory.jsonl.gz"):
            rows.append(dict(repo=r["repo"],files=len(r["sources"]),
                             reasons=Counter(t["status"] for t in r["rejected"]),
                             kinds=Counter(t["cohort"] for t in r["cases"])))
    assert len({t["repo"] for t in rows})==177
    jsonl(out/"baseline.jsonl",rows)
    old=exp169.tasks(exp178.BASE)+exp169.tasks(exp188.BASE)
    return dict(repos=len(rows),files=sum(t["files"] for t in rows),with_tasks=len({t["repo"] for t in old}),
                selected=Counter(t["cohort"] for t in old),reasons=sum((t["reasons"] for t in rows),Counter()),
                targeted_separate=Counter(t["cohort"] for t in exp169.tasks(exp196.BASE)))


if __name__=="__main__":
    command(run,__doc__)
