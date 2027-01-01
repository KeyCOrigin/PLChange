"""Historical controls only. Measure end-to-end planning including certificate verification."""
from math import ceil
from statistics import median
import platform
from random import Random
import sys
from time import perf_counter_ns
from ..core.data import ROOT
from ..verification.portfolio import optimize
from ..verification.gate import select
from .exp97 import check_native
from .common import command,jsonl,grouped,read_rows
from . import exp193,exp212

BASE=ROOT/"evidence/225-timing"
METHODS={"full":lambda b:optimize(b,4,prune=False),"gate":lambda b:select(b,4)}


def capture(out):
    panels=list(exp193.panels())
    rows=[]
    rng=Random(225)
    for fn in METHODS.values():
        fn(panels[0][1])
    for rep in range(3):
        order=list(range(len(panels)))
        rng.shuffle(order)
        for i in order:
            meta,bank=panels[i]
            keys=list(METHODS)
            rng.shuffle(keys)
            for k in keys:
                start=perf_counter_ns()
                choice,proof=METHODS[k](bank)
                ns=perf_counter_ns()-start
                rows.append(dict(i=i,meta=meta,round=rep,method=k,ns=ns,choice=choice))
    jsonl(out/"times.jsonl.gz",rows)
    return dict(n=len(rows),machine=platform.machine(),system=platform.system(),python=platform.python_version())


def score(out):
    check_native(BASE/"capture")
    check_native(exp212.BASE/"result")
    refs=[r for r in read_rows(exp212.BASE/"result/frontiers.jsonl.gz") if r["meta"]["tag"]=="earlier_holdout"]
    raw=read_rows(BASE/"capture/times.jsonl.gz")
    rows=[]
    for i,ref in enumerate(refs):
        r=dict(i=i,phase=ref["meta"]["phase"],status=ref["selected"]["status"])
        for k in METHODS:
            group=[s for s in raw if s["i"]==i and s["method"]==k]
            assert sorted(t["round"] for t in group)==[0,1,2]
            assert all(dict(t["meta"],tag="earlier_holdout")==ref["meta"] and t["ns"]>0 and
                       all(t["choice"].get(x)==ref["selected"].get(x) for x in ("price","status","method"))
                       for t in group)
            r[k]=median(t["ns"] for t in group)
        rows.append(r)
    assert len(rows)*6==len(raw)
    jsonl(out/"medians.jsonl",rows)
    jsonl(out/"slower.jsonl",(r for r in rows if r["gate"]>=r["full"]))
    def metrics(v):
        d={}
        for name in METHODS:
            vals=sorted(r[name] for r in v)
            d[name]=dict(median_us=median(vals)/1000,p95_us=vals[ceil(.95*len(vals))-1]/1000)
        return dict(d,n=len(v),slower=sum(t["gate"]>=t["full"] for t in v))
    return {k:metrics(v) for k,v in grouped(rows,lambda r:r["phase"]+"."+r["status"]).items()}


if __name__=="__main__":
    timed="--time" in sys.argv
    if timed:
        sys.argv.remove("--time")
    command(capture if timed else score,__doc__)
