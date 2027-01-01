"""Controlled source-based sensitivity. Keep late reset phase fixed or redraw it adversarially."""
from collections import Counter
from itertools import product
import sys

from ..core.data import ROOT,read
from ..verification.compact import fixed
from ..verification.routing import solve,verify
from ..verification.third import fallback
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp185

BASE=ROOT/"evidence/186-uncertainty"


def observe(path,length):
    """Logger retains each expiry for L reports, cleared before the first post-reset scan."""
    values=[sum((v>>(10+k)&1)<<j for j,k in enumerate(exp185.SITES)) for v in path[-8:]]
    result="0"*8
    for i in range(8):
        bits=0
        for v in values[max(0,i+1-length):i+1]:
            bits|=v
        result+=format(bits,"x")
    return result


def data():
    check_native(exp185.BASE/"result")
    check_native(exp185.BASE/"capture")
    if read(exp185.BASE/"result/summary.json")["mismatches"]:
        raise ValueError("Rejected run")
    return {(r["dt"],r["cut"]):r["paths"] for r in read_rows(exp185.BASE/"capture/paths.jsonl.gz")}


def menu(raw,dt,length,delta,kind,*,cuts=range(8,61)):
    if kind not in ("known","stable","vary"):
        raise ValueError("phase")
    b={}
    for c in cuts:
        delay=0 if kind=="known" else delta
        # The action is a requested cut, NOT the actual late cut. Bill the
        # slowest version even when the phase has been determined.
        j=dict(cut=8,requested=c,period=dt,late=delay,times=[dt*i for i in range(c+delay-8,c+delay+8)])
        rows=[[observe(p,length) for p in raw[dt,c+i]] for i in ([0] if not delay else [0,delay])]
        b[str(c)]=[j,[rows] if kind=="vary" else [[r] for r in rows]]
    return b


def tasks():
    raw=data()
    for dt,h in product(exp185.PERIODS,(1,2,3,4,8)):
        for kind in ("known","stable","vary"):
            for delta in ([0] if kind=="known" else [1,2,4,8]):
                yield dict(dt=dt,hold=h,delta=delta,phase=kind),menu(raw,dt,h,delta,kind)


def predict(out):
    rows=[dict(**x,decision=fallback(b,4),compact=fixed(b,4)) for x,b in tasks()]
    jsonl(out/"predictions.jsonl.gz",rows)
    return dict(cells=len(rows),feedback=sum(r["decision"]["choice"]=="feedback" for r in rows))


def audit(out):
    check_native(BASE/"predictions")
    rows=[]
    proofs=[]
    for (meta,b),r in zip(tasks(),read_rows(BASE/"predictions/predictions.jsonl.gz"),strict=True):
        if any(r[k]!=v for k,v in meta.items()):
            raise ValueError("shifted scenario")
        refs=solve(b,4,["fixed","feedback"])
        f,a=refs.values()
        p,c=r["decision"]["plan"],r["compact"]
        verify(b,4,dict(**refs,selected=p,compact=c))
        if len({t["status"] for t in (a,f,c,p)})!=1:
            raise ValueError("status")
        row=dict(meta,status=a["status"],pred=r["decision"]["choice"],reason=r["decision"]["features"]["reason"],
                 work={k:v["work"] for k,v in dict(**refs,compact=c,selected=p).items()})
        if a["status"]=="planned":
            if c["price"]!=f["price"] or not a["price"]<=p["price"]<=c["price"]:
                raise ValueError("invalid plan")
            row.update(fixed=f["price"],active=a["price"],selected=p["price"],gain=f["price"]-a["price"],
                       regret=p["price"]-a["price"],net=total(c)-total(a),vs_compact=total(c)-total(p),
                       depth=a["rounds"],trials=c["rounds"],actions=c["fixed"])
        else:
            row["pair"]=a["pair"]
        rows.append(row)
        proofs.append(dict(meta,plans=refs))
    jsonl(out/"outcomes.jsonl",rows)
    jsonl(out/"plans.jsonl.gz",proofs)
    jsonl(out/"failures.jsonl",(t for t in rows if t["status"]!="planned" or t["regret"]))
    return {k:dict(n=len(v),solved=sum("gain" in r for r in v),positive=sum(bool(r.get("gain")) for r in v),
                   net_positive=sum(r.get("net",0)>0 for r in v),activated=sum(r["pred"]=="feedback" for r in v),
                   missed=sum(bool(r.get("regret")) for r in v),max_gain=max(r.get("gain",0) for r in v))
            for k,v in grouped(rows,lambda r:r["phase"]).items()}


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else audit,__doc__)
