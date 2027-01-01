"""Post-failure regression on old line with conservative ambiguity graphs. Preserve policy receipts."""
from collections import Counter
import sys

from ..core.data import ROOT,sha,write
from ..verification.ambiguity import propose
from ..verification.priced import total
from ..verification.routing import verify
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp186

BASE=ROOT/"evidence/192-graphs"
OPTIONS=dict(main=(True,256,4),collapse=(False,256,4),cap64=(True,64,4),shallow=(True,256,2))


def lock():
    return {p:sha((ROOT/p).read_bytes()) for p in ("plcbench/verification/ambiguity.py",
            "plcbench/audit/exp192.py","plcbench/audit/exp193.py")}


def forecasts(out,panels,options=OPTIONS):
    rows=[]
    for meta,b in panels:
        decisions={k:propose(b,4,retain=s,limit=n,depth=d) for k,(s,n,d) in options.items()}
        rows.append(dict(meta=meta,decisions=decisions))
    jsonl(out/"predictions.jsonl.gz",rows)
    write(out/"lock.json",lock())
    return dict(cases=len(rows),options=sorted(options))


def evaluate(r,b,refs):
    f,a=refs["fixed"],refs["feedback"]
    plans={k:t["plan"] for k,t in r["decisions"].items()}
    verify(b,4,dict(**refs,**plans))
    if len({p["status"] for p in [*plans.values(),f,a]})!=1:
        raise ValueError("feasibility")
    for tag,p in plans.items():
        x=r["decisions"][tag]
        s=dict(r["meta"],method=tag,status=p["status"],mode=x["mode"],states=x["states"],
               graphs=x["graphs"],work=p["work"],exact_work=a["work"])
        if p["status"]=="planned":
            if not a["price"]<=p["price"]<=f["price"]:
                raise ValueError("invalid price")
            s.update(positive=f["price"]>a["price"],gain=f["price"]-p["price"],regret=p["price"]-a["price"],
                     predicted=p["price"],optimal=a["price"],net_vs_exact=total(a)-total(p),
                     fixed_price=f["price"],path=p["path"],rounds=p["rounds"])
        yield s


def report(out,rows):
    jsonl(out/"scores.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",(r for r in rows if r.get("regret") or r["status"]!="planned"))
    def metrics(v):
        return dict(n=len(v),solved=sum("regret" in r for r in v),opportunities=sum(r.get("positive",0) for r in v),
                    taken=sum(bool(r.get("gain")) for r in v),suboptimal=sum(bool(r.get("regret")) for r in v),
                    regret=sum(r.get("regret",0) for r in v),work=sum(r["work"] for r in v),
                    exact_work=sum(r["exact_work"] for r in v))
    return {g:metrics(v) for g,v in grouped(rows,lambda t:t["method"]+"."+t["phase"]).items()}


def audit(out):
    check_native(BASE/"predictions")
    check_native(exp186.BASE/"result")
    refs=read_rows(exp186.BASE/"result/plans.jsonl.gz")
    preds=read_rows(BASE/"predictions/predictions.jsonl.gz")
    rows=[]
    for (meta,b),r,ref in zip(exp186.tasks(),preds,refs,strict=True):
        if r["meta"]!=meta or any(ref[k]!=v for k,v in meta.items()):
            raise ValueError("unpaired")
        rows.extend(evaluate(r,b,ref["plans"]))
    return report(out,rows)


if __name__=="__main__":
    pred="--predict" in sys.argv
    if pred:
        sys.argv.remove("--predict")
    command((lambda out:forecasts(out,exp186.tasks())) if pred else audit,__doc__)
