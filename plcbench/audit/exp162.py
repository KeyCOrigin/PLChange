"""Tightened fixed lower bound on known splits and fresh, synthetic two-version reports."""
from collections import Counter
from random import Random
import sys

from ..core.data import ROOT
from ..verification.bounded import dispatch
from ..verification.routing import solve,verify
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import allowed
from .exp158 import dataset
from .exp160 import cases,BASE as ART

BASE=ROOT/"evidence/162-triples"


def latent():
    """Each random test is a robust binary partition of 6 hidden worlds, not real PLC data."""
    rng=Random(162031)
    for i in range(240):
        bank={}
        for j,m in enumerate(rng.sample(range(1,32),3+i%6)):
            dt=10 if i<120 else rng.choice((2,5,8,40,80,150,300))
            groups=[]
            for v in range(2):
                paths=["0"*16]+["0"*8+("4" if m>>(k+v*3)&1 else "0")*8 for k in range(3)]
                groups.append([paths])
            bank[str(j)]=(dict(cut=8,times=[dt*s for s in range(16)]),groups)
        yield str(i),bank


def predict(out):
    rows=[]
    for k,bank in latent():
        rows.append(dict(id=k,input=bank,decision=dispatch(bank,3,triples=True)))
    jsonl(out/"forecasts.jsonl.gz",rows)
    return dict(new_synthetic=len(rows),calls=sum(t["decision"]["choice"]=="feedback" for t in rows))


def run(out):
    check_native(BASE/"predictions")
    check_native(ART/"result")
    rows=[]
    def compare(k,group,w,bank,ref,r):
        p=r["plan"]
        verify(bank,w,dict(chosen=p))
        a,b=ref["fixed"],ref["feedback"]
        if p["status"]!=a["status"]:
            raise ValueError("Changed feasibility")
        item=dict(id=k,group=group,choice=r["choice"],reason=r["features"]["reason"],
                  n=len(bank),work=p["work"],status=p["status"])
        if p["status"]=="planned":
            floor=r["features"].get("fixed_floor")
            if floor is not None and floor>a["price"] or p["price"]<b["price"]:
                raise ValueError("Invalid bound")
            if r["choice"]=="feedback" and not p["price"]<floor:
                raise ValueError("Activated without strict margin")
            item.update(cost=[a["price"],b["price"],p["price"]],floor=floor,
                        opportunity=b["price"]<a["price"],gap=p["price"]-b["price"],depth=b["rounds"])
            if item["gap"]:
                item.update(ref=ref,decision=r)
        rows.append(item)
    for (k,bank),t in zip(cases(),read_rows(ART/"result/controls.jsonl.gz"),strict=True):
        if k!=t["id"]:
            raise ValueError("Partition mismatch")
        compare(k,"binary",4,bank,t["plans"],dispatch(bank,4,triples=True))
    for (k,bank),t in zip(latent(),read_rows(BASE/"predictions/forecasts.jsonl.gz"),strict=True):
        decision=dispatch(bank,3,triples=True)
        if k!=t["id"] or decision["choice"]!=t["decision"]["choice"]:
            raise ValueError("Latent drift")
        ref=solve(bank,3,["fixed","feedback"])
        verify(bank,3,ref)
        compare(k,"synthetic_flat" if int(k)<120 else "synthetic_skew",3,bank,ref,t["decision"])
    for r,_,ref in dataset():
        bank=allowed(r)
        compare(r["id"],"regression",r["width"],bank,ref,dispatch(bank,r["width"],triples=True))
    jsonl(out/"cases.jsonl.gz",rows)
    jsonl(out/"misses.jsonl.gz",[r for r in rows if r.get("gap")])
    return {g:dict(n=len(v),eligible=sum(r["status"]=="planned" for r in v),
                   opportunities=sum(r.get("opportunity",False) for r in v),
                   calls=sum(r["choice"]=="feedback" for r in v),
                   misses=dict(Counter(r["reason"] for r in v if r.get("gap"))))
            for g,v in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else run,__doc__)
