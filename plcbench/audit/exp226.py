"""Paired cold-request cache and phase-subtable ablations. Historical regression only."""
from statistics import median
from random import Random
import sys
from time import perf_counter_ns
from ..core.data import ROOT
from ..chooser import choose,prepared
from ..verification.priced import catalogue
from ..verification.routing import verify
from ..verification.portfolio import split
from .exp97 import check_native
from .common import command,jsonl,grouped,read_rows
from . import exp193,exp212

BASE=ROOT/"evidence/226-reuse"
METHODS={k:dict(cached=a,reuse=b) for k,a,b in (("cold",False,False),("memo",True,False),
                                                ("slice",False,True),("both",True,True))}


def capture(out):
    rng=Random(226)
    rows=[]
    panels=list(exp193.panels())
    for args in METHODS.values():
        choose(panels[0][1],4,**args)
    for rep in range(3):
        order=list(range(len(panels)))
        rng.shuffle(order)
        for i in order:
            meta,b=panels[i]
            keys=list(METHODS)
            rng.shuffle(keys)
            for k in keys:
                start=perf_counter_ns()
                t,p=choose(b,4,**METHODS[k])
                ns=perf_counter_ns()-start
                rows.append(dict(i=i,rep=rep,method=k,meta=meta,choice=t,ns=ns))
    jsonl(out/"times.jsonl.gz",rows)
    return dict(runs=len(rows),replicates=3)


def score(out):
    check_native(BASE/"capture")
    check_native(exp212.BASE/"result")
    raw=read_rows(BASE/"capture/times.jsonl.gz")
    refs=[r for r in read_rows(exp212.BASE/"result/frontiers.jsonl.gz") if r["meta"]["tag"]=="earlier_holdout"]
    rows=[]
    for i,((meta,bank),ref) in enumerate(zip(exp193.panels(),refs,strict=True)):
        assert prepared(bank,4)==catalogue(bank,4)
        t,p=choose(bank,4)
        verify(bank,4,p["hidden"]["plans"])
        for b,s in zip(split(bank) if "seen" in p else [],p.get("seen",[]),strict=True):
            verify(b,4,s["plans"])
        assert all(t.get(k)==ref["selected"].get(k) for k in ("method","status","price"))
        r=dict(meta=meta,status=t["status"])
        for k in METHODS:
            v=[s for s in raw if s["method"]==k and s["i"]==i]
            assert sorted(s["rep"] for s in v)==[0,1,2]
            assert all(s["meta"]==meta and s["ns"]>0 and
                       all(s["choice"].get(x)==t.get(x) for x in ("status","method","price","work")) for s in v)
            r[k]=median(s["ns"] for s in v)
        rows.append(r)
    assert len(rows)*12==len(raw)
    jsonl(out/"medians.jsonl",rows)
    jsonl(out/"slower.jsonl",(r for r in rows if r["both"]>=r["cold"]))
    return {k:dict(n=len(v),slower=sum(r["both"]>=r["cold"] for r in v),
                   median_us={m:median(r[m] for r in v)/1000 for m in METHODS})
            for k,v in grouped(rows,lambda s:s["meta"]["phase"]+"."+s["status"]).items()}


if __name__=="__main__":
    flag="--time" in sys.argv
    if flag:
        sys.argv.remove("--time")
    command(capture if flag else score,__doc__)
