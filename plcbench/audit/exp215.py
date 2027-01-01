"""Paired cross-project endpoint logger versus priced event logger and stable clock observation."""
import sys
from collections import Counter
from ..core.data import ROOT
from ..verification.gate import select
from ..verification.portfolio import optimize
from . import exp175,exp205,exp207
from .exp97 import check_native
from .common import command,jsonl,grouped,read_rows

BASE=ROOT/"evidence/215-transfer"


def modes(raw):
    yield "bounded",raw
    # Clock 16 shifts time at index 8 by +1 ms. The same flag is reused across probes.
    yield "paired_clock",{tag:[j,[[g[0][0]],[g[0][16]]]] for tag,(j,g) in raw.items()}


def evaluate(out,base):
    check_native(base/"bank")
    proofs=[]
    rows=[]
    for t in read_rows(base/"bank/banks.jsonl.gz"):
        for mode,b in modes(t["all"]):
            v,p=select(b,t["width"])
            a,_=optimize(b,t["width"],prune=False)
            if any(v.get(k)!=a.get(k) for k in ("status","method","price")):
                raise ValueError("referee disagreement")
            info=dict(case=t["case"],view=t["view"],repo=t["repo"],unit=t["unit"],mode=mode,width=t["width"])
            proofs.append(dict(info,decision=v,proof=p))
            rows.append(dict(info,decision=v,fixed=p["hidden"]["plans"]["fixed"].get("price")))
    pairs=[]
    for (case,mode),vs in grouped(rows,lambda r:(r["case"],r["mode"])).items():
        assert [t["view"] for t in vs]==["end","event"]
        for setup in (20,1000):
            choices=[]
            for r in vs:
                t=r["decision"]
                if t["status"]=="planned":
                    extra=setup if r["view"]=="event" else 0
                    choices.append(dict(view=r["view"],method=t["method"],rounds=t["rounds"],
                                        price=t["price"]+extra,copies=t["copies"],path=t["path"]))
            best=min(choices,key=lambda x:x["price"]) if choices else None
            work=sum(t["decision"]["work"] for t in vs)
            pairs.append(dict(case=case,repo=vs[0]["repo"],mode=mode,setup=setup,work=work,options=choices,
                              best=best,total_milli=best["price"]*1000+work if best else None))
    jsonl(out/"proofs.jsonl.gz",proofs)
    jsonl(out/"views.jsonl",rows)
    jsonl(out/"selection.jsonl",pairs)
    jsonl(out/"failures.jsonl",(r for r in pairs if not r["best"]))
    return {k:dict(n=len(v),solved=sum(bool(r["best"]) for r in v),
                   routes=Counter(r["best"]["method"]+"."+r["best"]["view"] for r in v if r["best"]),
                   multi=sum(bool(r["best"]) and r["best"]["rounds"]>1 for r in v))
            for k,v in grouped(pairs,lambda r:r["mode"]+"."+str(r["setup"])).items()}


def main(base,source,runtime):
    if "--prepare" in sys.argv:
        sys.argv.remove("--prepare")
        command(lambda out:exp175.prepare(out,source,runtime),__doc__)
    else:
        command(lambda out:evaluate(out,base),__doc__)


if __name__=="__main__":
    main(BASE,exp205.BASE,exp207.BASE)
