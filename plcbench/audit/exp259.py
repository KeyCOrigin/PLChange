"""A single observed lag cannot certify subsequent actions when the execution phase can drift."""
from collections import Counter
from ..core.data import ROOT
from ..chooser import choose
from ..verification.routing import verify
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp257,exp258

BASE=ROOT/"evidence/259-drift"


def run(out):
    check_native(exp258.BASE/"result")
    known={(r["delay"],r["mode"]):r for r in read_rows(exp258.BASE/"result/curves.jsonl") if r["hold"]==3}
    results=[]
    proofs=[]
    for meta,bank in exp257.banks():
        ref=known.pop((meta["delay"],meta["mode"]))
        # The adversary can choose either lag on EACH new test, even at the same control input.
        mixed={k:[job,[[path for group in groups for path in group]]] for k,(job,groups) in bank.items()}
        decision,proof=choose(mixed,3,quality="unverified")
        plans=proof["hidden"]["plans"]
        verify(mixed,3,plans)
        cost=decision.get("price")
        if cost is not None and (ref["hidden"] is None or cost<ref["hidden"]):
            raise ValueError("drifting phase improved on a known subset")
        status="lost" if cost is None else "costlier" if cost>ref["hidden"] else "equal"
        results.append(dict(meta,persistent=ref["hidden"],drift=cost,status=status,
                            chosen=decision.get("method","unresolved"),fixed=plans["fixed"].get("price")))
        proofs.append(dict(meta,**proof))
    assert not known
    jsonl(out/"costs.jsonl",results)
    jsonl(out/"policies.jsonl.gz",proofs)
    jsonl(out/"failures.jsonl",[r for r in results if r["status"]!="equal"])
    return dict(n=len(results),compared=Counter(t["status"] for t in results),
                strategies=Counter(t["chosen"] for t in results))


if __name__=="__main__":
    command(run,__doc__)
