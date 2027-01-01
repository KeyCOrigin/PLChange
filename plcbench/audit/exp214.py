"""Bounded gate against exhaustive portfolio. Preserve every plan and net cost failure."""
from ..core.data import ROOT
from ..verification.gate import select
from ..verification.portfolio import decide
from . import exp212
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/214-prune"


def run(out):
    check_native(exp212.BASE/"result")
    labels=read_rows(exp212.BASE/"result/frontiers.jsonl.gz")
    rows=[]
    proofs=[]
    for (m,b),r in zip(exp212.panels(),labels,strict=True):
        assert r["meta"]==m
        for fee in ([20,5000] if m["phase"]=="stable" else [20]):
            ref=decide(r["proof"],fee)
            t,p=select(b,4,fee)
            keys=("method","price","status")
            equal=all(t.get(k)==ref.get(k) for k in keys)
            rows.append(dict(meta=m,fee=fee,ok=equal,decision=t,ref=ref,full=r["full_work"]))
            proofs.append(dict(meta=m,fee=fee,proof=p))
    jsonl(out/"verified.jsonl.gz",proofs)
    jsonl(out/"cost.jsonl.gz",rows)
    jsonl(out/"disagree.jsonl",(r for r in rows if not r["ok"]))
    return {k:dict(n=len(v),errors=sum(not r["ok"] for r in v),
                   expanded=sum(r["decision"]["expanded"] for r in v),
                   branches=sum(r["decision"]["branches_checked"] for r in v),
                   work=sum(r["decision"]["work"] for r in v),full=sum(r["full"] for r in v),
                   increases=sum(r["decision"]["work"]>r["full"] for r in v))
            for k,v in grouped(rows,lambda r:str(r["fee"])+"."+r["meta"]["phase"]).items()}


if __name__=="__main__":
    command(run,__doc__)
