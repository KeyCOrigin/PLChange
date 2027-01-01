"""Shared-work exact portfolio versus unpruned solvers. One model, two historical grids."""
from collections import Counter
from ..core.data import ROOT
from ..verification.portfolio import optimize
from .common import command,jsonl,grouped,read_rows
from . import exp186,exp193
from .exp97 import check_native

BASE=ROOT/"evidence/212-choice"


def panels():
    for tag,fn in (("development",exp186.tasks),("earlier_holdout",exp193.panels)):
        for meta,b in fn():
            yield dict(tag=tag,**meta),b


def evaluate(meta,b,width,*,fee=20):
    choice,p=optimize(b,width,fee=fee)
    # Pay for the work actually done. Separately retain a complete frontier for tariff sweeps.
    ref,full=optimize(b,width,fee=fee,prune=False)
    for k in ("status","method","price","branches"):
        if choice.get(k)!=ref.get(k):
            raise ValueError(("incorrect prune",k,meta))
    fixed=full["hidden"]["plans"]["fixed"]
    adaptive=full["hidden"]["plans"]["feedback"]
    row=dict(meta=meta,selected=choice,full_work=ref["work"],proof=full,reason=p["hidden"]["reason"],
             lower_pruned="min_fee" in p,fixed=fixed.get("price"),feedback=adaptive.get("price"))
    if fixed["status"]=="planned":
        fixed_work=full["hidden"]["work"]-adaptive["work"]
        row.update(saved=fixed["price"]-choice["price"],fixed_work=fixed_work,
                   net_milli=fixed["price"]*1000+fixed_work-choice["total_milli"])
    return row


def summary(v):
    return dict(n=len(v),choices=Counter(r["selected"].get("method","unresolved") for r in v),
                solved=sum(r["selected"]["status"]=="planned" for r in v),
                hidden_fixed_solved=sum(r["fixed"] is not None for r in v),
                rescued=sum(r["fixed"] is None and r["selected"]["status"]=="planned" for r in v),
                saved=sum(r.get("saved",0) for r in v),net_positive=sum(r.get("net_milli",0)>0 for r in v),
                net_negative=sum(r.get("net_milli",0)<0 for r in v),
                work=sum(r["selected"]["work"] for r in v),reference=sum(r["full_work"] for r in v),
                pruned=Counter(r["reason"] for r in v))


def run(out):
    rows=[evaluate(m,b,4) for m,b in panels()]
    # Independent earlier archives are an additional check against price or menu drift.
    k=0
    for folder,name in ((exp186.BASE,"plans"),(exp193.BASE,"proofs")):
        check_native(folder/"result")
        for r in read_rows(folder/"result"/(name+".jsonl.gz")):
            for method in ("fixed","feedback"):
                assert rows[k][method]==r["plans"][method].get("price")
            k+=1
    assert k==len(rows)
    jsonl(out/"frontiers.jsonl.gz",rows)
    jsonl(out/"failures.jsonl",(dict(meta=r["meta"],decision=r["selected"]) for r in rows
                                if r["selected"]["status"]!="planned" or r.get("net_milli",0)<0))
    return {k:summary(v) for k,v in grouped(rows,lambda r:r["meta"]["phase"]).items()}


if __name__=="__main__":
    command(run,__doc__)
