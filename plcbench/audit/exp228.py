"""Paired timeout lifetime mechanism. Emulate cold method state versus skipped calls versus owner feed."""
from itertools import product
from ..core.data import ROOT
from . import exp227,dual
from .exp97 import check_native
from .common import read_rows,jsonl

BASE=ROOT/"evidence/228-lifetime"


def grid():
    check_native(exp227.BASE/"result")
    findings=read_rows(exp227.BASE/"result/findings.jsonl")
    delays=sorted({t["ms"] for t in findings if t["status"]=="stack_timeout" and t["batch"]=="parent"})
    for pt in delays:
        for dt,gap,mode in product((10,100,1000,12000),(0,pt-1,pt,pt+1,2*pt),
                                   ("cold","retained","owner")):
            # The command is first active at t=0. A false sample intervenes when gap>0.
            times=[0]+([dt,gap] if gap else [])
            start=gap
            times+=sorted({start+t for t in (dt,pt-1,pt,pt+dt)})
            signals=[int(not gap or t!=dt) for t in times]
            arm=["v",0]
            call=["call",0,arm,["const",pt,"time"]]
            clear=["call",0,["const",0,"bool"],["const",pt,"time"]]
            body=[clear,call] if mode=="cold" else [call]
            ops=[call] if mode=="owner" else [["if",[[arm,body]],[]]]
            m=dict(ops=ops,ports=[0],types=["bool"],first=[0],stages=["ton"],register=None)
            yield dict(pt=pt,gap=gap,step=dt,mode=mode,model=m,job=dict(times=times,signals=signals,cut=1))


def score(out,rows):
    traces=[]
    for r in rows:
        pt,mode=r["pt"],r["mode"]
        times=r["job"]["times"]
        start=r["gap"]
        actual=next((t for t,x in zip(times,r["python"]) if x&1),None)
        # A fresh positive-PT timer first sees the enable at the current invocation.
        expected=next((t for t,x in zip(times,r["job"]["signals"]) if x and mode!="cold"
                       and t>=(start if mode=="owner" else 0)+pt),None)
        assert actual==expected
        traces.append(dict(pt=pt,mode=mode,gap=start,dt=r["step"],first=actual,
                           immediate=bool(start and actual==start),early=actual is not None and actual<start+pt))
    jsonl(out/"lifetimes.jsonl",traces)
    jsonl(out/"early.jsonl",(r for r in traces if r["early"]))
    return {m:dict(n=len(g),expired=sum(r["first"] is not None for r in g),
                   early=sum(r["early"] for r in g),immediate=sum(r["immediate"] for r in g))
            for m in ("cold","retained","owner") if (g:=[r for r in traces if r["mode"]==m])}


if __name__=="__main__":
    dual.main(BASE,grid,score)
