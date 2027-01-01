"""Interleave measured planner-only runs on held-out phase scenarios. Replay timings as data."""
from math import ceil
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from ..core.data import ROOT,write
from ..verification.ambiguity import propose
from ..verification.compact import fixed
from ..verification.routing import solve,verify
from ..verification.third import fallback
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp193

BASE=ROOT/"evidence/195-timing"
METHODS={"compact":lambda b:fixed(b,4),"exact":lambda b:solve(b,4,["feedback"])["feedback"],
         "precheck":lambda b:fallback(b,4)["plan"],"graph":lambda b:propose(b,4,limit=256)["plan"]}


def capture(out):
    data=list(exp193.panels())
    rng=Random(195)
    rows=[]
    for fn in METHODS.values():
        fn(data[0][1])
    for repeat in range(5):
        keys=list(range(len(data)))
        rng.shuffle(keys)
        for k in keys:
            meta,b=data[k]
            order=list(METHODS)
            rng.shuffle(order)
            plans={}
            for m in order:
                start=perf_counter_ns()
                p=METHODS[m](b)
                ns=perf_counter_ns()-start
                plans[m]=p
                rows.append(dict(meta,method=m,run=repeat,case=k,ns=ns,status=p["status"],
                                 work=p["work"],price=p.get("price")))
            verify(b,4,plans)
    jsonl(out/"timings.jsonl.gz",rows)
    return dict(runs=len(rows),os=platform.system(),machine=platform.machine(),python=platform.python_version())


def audit(out):
    check_native(BASE/"capture")
    check_native(exp193.BASE/"result")
    refs=read_rows(exp193.BASE/"result/proofs.jsonl.gz")
    raw=read_rows(BASE/"capture/timings.jsonl.gz")
    rows=[]
    for k,v in grouped(raw,lambda r:r["case"]).items():
        if len(v)!=5*len(METHODS):
            raise ValueError("missing times")
        ref=refs[k]
        for m,obs in grouped(v,lambda r:r["method"]).items():
            if (m not in METHODS or sorted(r["run"] for r in obs)!=list(range(5))
                    or len({(r["work"],r["price"],r["status"]) for r in obs})!=1
                    or any(r[a]!=ref[a] for r in obs for a in ("dt","delta","hold","phase"))):
                raise ValueError("unstable run")
            f,a=ref["plans"]["fixed"],ref["plans"]["feedback"]
            goal=a if m in ("graph","exact") else f
            if any(r["status"]!=goal["status"] or r["ns"]<1 or m!="precheck" and
                   r["price"]!=goal.get("price") for r in obs):
                raise ValueError("quality drift")
            rows.append(dict(case=k,phase=obs[0]["phase"],method=m,ns=median(r["ns"] for r in obs),
                             status=f["status"],work=obs[0]["work"]))
    if len(rows)!=len(refs)*len(METHODS):
        raise ValueError("missing measurements")
    jsonl(out/"medians.jsonl",rows)
    slow=[]
    for k,v in grouped(rows,lambda r:r["case"]).items():
        values={s["method"]:s["ns"] for s in v}
        if values["graph"]>=values["exact"]:
            slow.append(dict(case=k,ns=values))
    jsonl(out/"slow.jsonl",slow)
    def metrics(v):
        values=sorted(s["ns"] for s in v)
        return dict(n=len(v),median_us=median(values)/1000,p95_us=values[ceil(.95*len(v))-1]/1000)
    return dict(slower=len(slow),by_phase={k:metrics(v) for k,v in grouped(rows,lambda s:s["phase"]+"."+s["method"]).items()})


if __name__=="__main__":
    flag="--time" in sys.argv
    if flag:
        sys.argv.remove("--time")
    command(capture if flag else audit,__doc__)
