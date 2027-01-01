"""Conditional PT sensitivity of mirrored timer candidates. Never infer that a plant issues the enable."""
from collections import Counter
from itertools import product
from ..core.data import ROOT
from .common import jsonl,read_rows,grouped
from .exp97 import check_native
from . import dual,exp209

BASE=ROOT/"evidence/210-paired"


def grid(source):
    check_native(source/"source")
    for i,t in enumerate(read_rows(source/"source/candidates.jsonl")):
        if t["kind"]!="ton":
            continue
        actual=sorted({(s["a"],s["b"]) for s in t["calls"] if s["a"] and s["b"]})
        for a,b in sorted(set(actual)|{(5000,v) for v in (1000,4999,5000,5001,7000)}):
            if max(a,b)>20000:
                continue
            for dt,window in product((10,100,1000),("long","short","off")):
                times=list(range(0,max(a,b)+2*dt,dt))
                for mode in ("as_bound","paired"):
                    # Two PT ports, both bound to the same formal in the source.
                    ops=[["call",k,["v",0],["const",v,"time"]] for k,v in enumerate([a,a if mode=="as_bound" else b])]
                    model=dict(ops=ops,types=["bool"],first=[0],stages=["ton","ton"],ports=[0],register=None)
                    signals=[int(window=="long" or (window=="short" and x<min(a,b))) for x in times]
                    yield dict(repo=t["repo"],index=i,mode=mode,a=a,b=b,current=(a,b) in actual,dt=dt,
                               window=window,model=model,job=dict(signals=signals,times=times,cut=1))


def score(out,rows):
    tests=[]
    for _,v in grouped(rows,lambda r:(r["index"],r["a"],r["b"],r["dt"],r["window"])).items():
        if len(v)!=2:
            continue
        def first(r):
            return next((t for t,x in zip(r["job"]["times"],r["python"]) if x&2),None)
        a,b=map(first,v)
        t=v[0]
        dt=t["dt"]
        predicted=t["window"]=="long" and (t["a"]+dt-1)//dt!=(t["b"]+dt-1)//dt
        assert (a!=b)==predicted
        tests.append(dict({k:t[k] for k in ("repo","index","current","a","b","dt","window")},
                          observed=a,alternative=b,changed=a!=b))
    jsonl(out/"sensitivity.jsonl",tests)
    jsonl(out/"masked.jsonl",(r for r in tests if r["a"]!=r["b"] and not r["changed"]))
    return dict(pairs=len(tests),current_changed=sum(t["current"] and t["changed"] for t in tests),
                unequal=sum(t["a"]!=t["b"] for t in tests),
                changes=Counter(t["window"] for t in tests if t["changed"]))


if __name__=="__main__":
    dual.main(BASE,lambda:grid(exp209.BASE),score)
