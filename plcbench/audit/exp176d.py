"""Second-order stress. Can a successful two-test witness hide a cheaper third step?"""
from random import Random
import sys
from ..core.data import ROOT
from ..verification.third import fallback
from ..verification.routing import verify,solve
from ..verification.compact import fixed
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp176c

BASE=ROOT/"evidence/176d-refine"


def panels():
    check_native(exp176c.BASE/"predictions")
    for r in read_rows(exp176c.BASE/"predictions/decisions.jsonl.gz"):
        if r["group"] in ("synthetic.2.skew","synthetic.2.flat"):
            yield "replay."+r["group"].split(".")[-1],r["id"],3,r["bank"]
    rng=Random(176004)
    for w in (3,4):
        for i in range(180):
            bank={}
            for j,m in enumerate(rng.sample(range(1,1<<(2*w-1)),4+i%5)):
                dt=rng.choice((2,5,8,40,80,150,300))
                groups=[]
                for v in (0,1):
                    paths=["0"*16]+["0"*8+(str(1<<(w-1)) if m>>(k+v*w)&1 else "0")*8
                                   for k in range(w)]
                    groups.append([paths])
                bank[str(j)]=(dict(times=[dt*n for n in range(16)],cut=8),groups)
            yield "synthetic."+str(w),str(i),w,bank


def predict(out):
    rows=[dict(group=g,id=k,width=w,bank=b,early=fallback(b,w,tight=True),
               late=fallback(b,w,tight=True,refine=True)) for g,k,w,b in panels()]
    jsonl(out/"predictions.jsonl.gz",rows)
    return dict(total=len(rows))


def audit(out):
    check_native(BASE/"predictions")
    scores=[]
    witnesses=[]
    for r in read_rows(BASE/"predictions/predictions.jsonl.gz"):
        b,w=r["bank"],r["width"]
        p,d=r["early"]["plan"],r["late"]["plan"]
        refs=solve(b,w,["fixed","feedback"])
        f,a=refs.values()
        c=fixed(b,w)
        verify(b,w,dict(before=p,after=d,compact=c,**refs))
        if len({t["status"] for t in (p,d,c,f,a)})!=1:
            raise ValueError("invalid witness")
        s=dict(group=r["group"],id=r["id"],status=p["status"],extra=d["work"]-p["work"],
               visits=r["late"]["features"].get("visited",0),vs_compact=d["work"]-c["work"])
        if p["status"]=="planned":
            if not a["price"]<=d["price"]<=p["price"]<=f["price"]==c["price"]:
                raise ValueError("invalid bound")
            s.update(before=p["price"]-a["price"],after=d["price"]-a["price"],
                     improvement=p["price"]-d["price"],depth=a["rounds"],gain=f["price"]-a["price"])
            if s["before"] or s["after"]:
                witnesses.append(dict(s,exact=refs))
        scores.append(s)
    jsonl(out/"scores.jsonl.gz",scores)
    jsonl(out/"witnesses.jsonl.gz",witnesses)
    jsonl(out/"failures.jsonl.gz",(s for s in scores if s.get("after") or s["status"]!="planned"))
    return {k:dict(n=len(v),solved=sum("gain" in r for r in v),positive=sum(bool(r.get("gain")) for r in v),
                   before=sum(bool(r.get("before")) for r in v),after=sum(bool(r.get("after")) for r in v),
                   depth_over_3=sum(r.get("depth",0)>3 for r in v),
                   work=sum(r["extra"] for r in v),saving=sum(r.get("improvement",0) for r in v))
            for k,v in grouped(scores,lambda s:s["group"]).items()}


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else audit,__doc__)
