"""Post-failure regression on the frozen binary, uncertain version and PLC-derived banks."""
from collections import Counter
from ..core.data import ROOT
from ..verification.routing import solve,verify
from ..verification.third import fallback
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import allowed
from .exp158 import dataset,BASE as COMPACT
from .exp160 import cases,BASE as ART
from .exp162 import latent

BASE=ROOT/"evidence/164-third"
PREV=ROOT/"evidence/163-geometry/result"


def scenarios():
    check_native(ART/"result")
    check_native(COMPACT/"result")
    for (k,bank),t in zip(cases(),read_rows(ART/"result/controls.jsonl.gz"),strict=True):
        if k!=t["id"]:
            raise ValueError("Stale case")
        yield k,"binary",4,bank,t["plans"],None
    for k,bank in latent():
        yield k,"synthetic_flat" if int(k)<120 else "synthetic_skew",3,bank,solve(bank,3,["fixed","feedback"]),None
    for (r,_,ref),s in zip(dataset(),read_rows(COMPACT/"result/proofs.jsonl.gz"),strict=True):
        if s["id"]!=r["id"]:
            raise ValueError("Shifted fixed plan")
        yield r["id"],"regression",r["width"],allowed(r),ref,s["compact"]


def run(out):
    check_native(PREV)
    rows=[]
    plans=[]
    for (k,g,w,bank,ref,static),old in zip(scenarios(),read_rows(PREV/"cases.jsonl.gz"),strict=True):
        if (k,g)!=(old["id"],old["group"]):
            raise ValueError("Misaligned arm")
        d=fallback(bank,w)
        p=d["plan"]
        f=d["features"]
        verify(bank,w,dict(selected=p))
        if old["status"]!=p["status"] or f.get("visited",0)>64 or f.get("shortlist",0)>8:
            raise ValueError("Invalid fallback")
        row=dict(id=k,group=g,status=p["status"],choice=d["choice"],reason=f["reason"],work=p["work"],
                 expanded=f.get("visited",0),before=old.get("gap"),time_cost=None)
        if p["status"]=="planned":
            a,b=ref["fixed"],ref["feedback"]
            if f.get("fixed_floor",0)>a["price"] or p["price"]<b["price"]:
                raise ValueError("Invalid floor or oracle")
            if d["choice"]=="feedback" and p["price"]>=f["fixed_floor"]:
                raise ValueError("No guaranteed execution gain")
            row.update(gap=p["price"]-b["price"],time_cost=p["path"][-1],value=p["price"],
                       gain=a["price"]-p["price"],rounds=p["rounds"])
            if static:
                row.update(delta=total(p)-total(static),extra=p["work"]-static["work"])
            if row["gap"] or d["choice"]=="feedback":
                plans.append(dict(id=k,group=g,decision=d,optimal=ref if row["gap"] else None))
        rows.append(row)
    for name,items in (("scores",rows),("evidence",plans),("unresolved",[r for r in rows if r["status"]!="planned"]),
                       ("misses",[r for r in plans if r["optimal"]])):
        jsonl(out/f"{name}.jsonl.gz",items)
    return {g:dict(n=len(v),solved=sum(t["status"]=="planned" for t in v),
                   expanded=sum(bool(t["expanded"]) for t in v),
                   activated=sum(t["choice"]=="feedback" for t in v),
                   improved=sum(bool(t["before"]) and not t.get("gap") for t in v),
                   worse=sum(t.get("gap",0)>(t["before"] or 0) for t in v),
                   misses=dict(Counter(t["reason"] for t in v if t.get("gap"))))
            for g,v in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    command(run,__doc__)
