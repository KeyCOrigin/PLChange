"""Verify the fixed cost floor on all binary partitions and all prior regression banks."""
from collections import Counter
from ..core.data import ROOT
from ..verification.bounded import dispatch
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import allowed
from .exp158 import BASE as FIXED,dataset
from .exp160 import BASE as ORIGINAL,cases,score

BASE=ROOT/"evidence/161-guard"


def check(bank,w,ref):
    r=dispatch(bank,w)
    outcome=score(bank,r,ref) if w==4 else None
    if outcome is None:
        from ..verification.routing import verify
        verify(bank,w,dict(plan=r["plan"]))
        a,b=ref["fixed"],ref["feedback"]
        if a["status"]!=r["plan"]["status"]:
            raise ValueError("Feasibility changed")
        outcome="unresolved" if a["status"]!="planned" else (
                 "optimal" if b["price"]==r["plan"]["price"] else "missed")
    f=r["features"]
    floor=f.get("fixed_floor")
    exact=ref["fixed"].get("price")
    if floor is not None and floor>exact:
        raise ValueError("Lower bound exceeds optimum")
    if r["choice"]=="feedback" and not r["plan"]["price"]<floor:
        raise ValueError("No strict gain")
    return r,outcome


def run(out):
    check_native(ORIGINAL/"result")
    check_native(FIXED/"result")
    old=read_rows(ORIGINAL/"result/controls.jsonl.gz")
    artificial=[]
    for (k,bank),r in zip(cases(),old,strict=True):
        if r["id"]!=k:
            raise ValueError("Missing partition")
        chosen,status=check(bank,4,r["plans"])
        artificial.append(dict(id=k,previous=r["status"],status=status,chosen=chosen))
    rows=[]
    fixed=read_rows(FIXED/"result/proofs.jsonl.gz")
    for (r,_,ref),baseline in zip(dataset(),fixed,strict=True):
        if baseline["id"]!=r["id"]:
            raise ValueError("Changed cohort")
        chosen,status=check(allowed(r),r["width"],ref)
        p=chosen["plan"]
        static=baseline["compact"]
        item=dict(id=r["id"],group=r["group"],status=p["status"],quality=status,decision=chosen)
        if p["status"]=="planned":
            item.update(delta=total(p)-total(static),gain=static["price"]-p["price"],
                        plus=p["work"]-static["work"],price=p["price"])
        rows.append(item)
    errors=[r for r in rows if r["quality"]!="optimal" or r.get("delta",0)>0]
    for name,records in (("synthetic",artificial),("regression",rows),("losses",errors),
                         ("synthetic_misses",[t for t in artificial if t["status"] not in ("optimal","unresolved")])):
        jsonl(out/f"{name}.jsonl.gz",records)
    return dict(synthetic=dict(Counter(r["status"] for r in artificial)),
                before_after=dict(Counter(r["previous"]+"."+r["status"] for r in artificial)),
                regression={g:dict(n=len(rs),optimal=sum(r["quality"]=="optimal" for r in rs),
                                    plans=sum(r["status"]=="planned" for r in rs),
                                    feedback=sum(r["decision"]["choice"]=="feedback" for r in rs),
                                    delta=sum(r.get("delta",0) for r in rs))
                            for g,rs in grouped(rows,lambda r:r["group"]).items()})


if __name__=="__main__":
    command(run,__doc__)
