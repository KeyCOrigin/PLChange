"""Cost of reopening a three-step plan. Paired search-depth and residual-state ablations."""
from random import Random
import sys

from ..core.data import ROOT
from ..verification.deepen import improve
from ..verification.priced import total
from ..verification.routing import solve,verify
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp176d

BASE=ROOT/"evidence/184-depth"
OPTIONS=dict(early=(0,4),small=(24,4),depth3=(64,3),depth4=(64,4),more=(128,4),depth5=(128,5))


def samples():
    check_native(exp176d.BASE/"predictions")
    for r in read_rows(exp176d.BASE/"predictions/predictions.jsonl.gz"):
        if r["group"]=="synthetic.4":
            yield "known",r["id"],r["bank"]
    for seed in (1841,1842,1843):
        rng=Random(seed)
        for i in range(80):
            b={}
            for j,m in enumerate(rng.sample(range(1,128),4+i%5)):
                dt=rng.choice((2,5,8,40,80,150,300))
                groups=[]
                for version in (0,1):
                    paths=["0"*16]+["0"*8+("8" if m>>(version*4+k)&1 else "0")*8 for k in range(4)]
                    groups.append([paths])
                b[str(j)]=[dict(cut=8,times=[dt*t for t in range(16)]),groups]
            yield "seed"+str(seed),str(i),b


def predict(out):
    rows=[]
    for g,k,b in samples():
        choices={tag:improve(b,4,limit=limit,depth=d) for tag,(limit,d) in OPTIONS.items()}
        rows.append(dict(group=g,id=k,bank=b,choices=choices))
    jsonl(out/"decisions.jsonl.gz",rows)
    return dict(panels=len(rows),arms=len(OPTIONS))


def audit(out):
    check_native(BASE/"predictions")
    rows=[]
    cases=[]
    for r in read_rows(BASE/"predictions/decisions.jsonl.gz"):
        b=r["bank"]
        plans={k:t["plan"] for k,t in r["choices"].items()}
        refs=solve(b,4,["fixed","feedback"])
        verify(b,4,dict(**plans,**refs))
        a=refs["feedback"]
        if len({p["status"] for p in [*plans.values(),*refs.values()]})!=1:
            raise ValueError("feasibility")
        errors={}
        for tag,p in plans.items():
            d=r["choices"][tag]
            if d["expanded"]>OPTIONS[tag][0]:
                raise ValueError("work cap")
            s=dict(group=r["group"],id=r["id"],method=tag,status=p["status"],expanded=d["expanded"],
                   reason=d["lookahead"],overhead=d["overhead"],work=p["work"])
            if p["status"]=="planned":
                if not a["price"]<=p["price"]<=plans["early"]["price"]<=refs["fixed"]["price"]:
                    raise ValueError("inadmissible plan")
                s.update(depth=a["rounds"],regret=p["price"]-a["price"],net=total(plans["early"])-total(p),
                         improvement=plans["early"]["price"]-p["price"])
                errors[tag]=s["regret"]
            rows.append(s)
        if any(errors.values()) or not errors:
            cases.append(dict(id=r["id"],group=r["group"],regret=errors,refs=refs))
    jsonl(out/"scores.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",cases)
    def metrics(rs):
        return dict(n=len(rs),solved=sum("regret" in s for s in rs),miss=sum(bool(s.get("regret")) for s in rs),
                    reached=sum(s["expanded"]>0 for s in rs),extra=sum(s["overhead"] for s in rs),
                    net=sum(s.get("net",-s["overhead"]) for s in rs))
    jsonl(out/"seeds.jsonl",(dict(group=k,**metrics(v)) for k,v in
                            grouped(rows,lambda s:s["group"]+"."+s["method"]).items()))
    return {k:metrics(v) for k,v in grouped(rows,lambda s:("old." if s["group"]=="known" else "fresh.")
                                             +s["method"]).items()}


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else audit,__doc__)
