"""Regress the one varying-clock miss and validate the exact one-error neighborhood reduction."""
from ..verification.joint import joint
from ..verification.priced import total
from ..verification.routing import verify
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp186,exp192,exp193


def audit(out):
    rows=[]
    proofs=[]
    for batch,src,graph,tasks in (("old",exp186.BASE,exp192.BASE,exp186.tasks()),
                                  ("settings",exp193.BASE,exp193.BASE,exp193.panels())):
        check_native(src/"result")
        check_native(graph/"predictions")
        refs=read_rows(src/"result"/("plans.jsonl.gz" if batch=="old" else "proofs.jsonl.gz"))
        pred=read_rows(graph/"predictions/predictions.jsonl.gz")
        for (meta,b),r,t in zip(tasks,refs,pred,strict=True):
            if meta["phase"]!="vary":
                continue
            if meta!=t["meta"] or any(r[k]!=v for k,v in meta.items()):
                raise ValueError("order")
            old=t["decisions"]["main"]["plan"]
            p=joint(b,4)["plan"]
            a=r["plans"]["feedback"]
            verify(b,4,dict(joint=p))
            if p["status"]!=a["status"]:
                raise ValueError("status")
            s=dict(meta,batch=batch,work=p["work"],exact_work=a["work"],graph_work=old["work"],
                   status=a["status"])
            if a["status"]=="planned":
                s.update(before=old["price"]-a["price"],after=p["price"]-a["price"],net=total(old)-total(p))
            if s.get("before") or s.get("after"):
                proofs.append(dict(s,joint=p,exact=a,graph=old))
            rows.append(s)
    jsonl(out/"scores.jsonl",rows)
    jsonl(out/"witnesses.jsonl.gz",proofs)
    jsonl(out/"failures.jsonl",(s for s in rows if s.get("after") or s["status"]!="planned"))
    return {k:dict(n=len(v),planned=sum("after" in s for s in v),before=sum(bool(s.get("before")) for s in v),
                   after=sum(bool(s.get("after")) for s in v),extra=sum(s["work"]-s["graph_work"] for s in v),
                   full=sum(s["exact_work"] for s in v),joint=sum(s["work"] for s in v))
            for k,v in grouped(rows,lambda s:s["batch"]).items()}


if __name__=="__main__":
    command(audit,__doc__)
