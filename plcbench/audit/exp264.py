"""Check actual elapsed-time readings against a second interpreter before any telemetry ablation."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..elapsed import native
from ..networks.timeline import run
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp244,exp245,exp255,exp261,exp262

BASE=ROOT/"evidence/264-elapsed"


def cohorts():
    for batch,source,capture,_ in exp255.cohorts():
        yield batch,source,capture
    yield "caller_replay",exp261.BASE,exp262.BASE


def cases():
    for batch,source,capture in cohorts():
        check_native(capture/"result")
        blocked={t["id"] for t in read_rows(capture/"result/agreement.jsonl") if t["errors"]}
        for t in exp244.cases(source):
            if t["id"] not in blocked:
                yield dict(t,batch=batch)


def capture(out):
    builds=[]
    rows=[]
    items=list(cases())
    for i in range(0,len(items),6):
        group=items[i:i+6]
        with native({t["id"]:t["model"] for t in group}) as (execute,meta):
            builds.append(meta)
            for t in group:
                for a in exp245.actions(t):
                    j=exp245.job(t,a)
                    rows.append(dict(id=t["id"],action=a,elapsed=[execute(t["id"],j,k) for k in exp245.sites(t)]))
    jsonl(out/"paths.jsonl.gz",rows)
    jsonl(out/"builds.jsonl",builds)
    return dict(models=len(items),runs=3*len(rows))


def expected(model,j,k):
    _,log=run(model,j,k,record=True)
    values=[0]*len(model["stages"])
    history=[]
    for i,r in enumerate(log):
        if i==j["cut"] and k is not None and k<len(values):
            values[k]=0
        for stage,enable,pt,q,age in r["events"]:
            values[stage]=age
        history.append(values[:])
    return [list(v) for v in zip(*history[-8:],strict=True)]


def replay(out):
    check_native(BASE/"capture")
    records=read_rows(BASE/"capture/paths.jsonl.gz")
    jobs=((t,a) for t in cases() for a in exp245.actions(t))
    failures=[]
    n=Counter()
    for (t,a),row in zip(jobs,records,strict=True):
        assert row["id"]==t["id"] and row["action"]==a
        j=exp245.job(t,a)
        for k,x in zip(exp245.sites(t),row["elapsed"],strict=True):
            y=expected(t["model"],j,k)
            if x!=y:
                failures.append(dict(id=t["id"],action=a,reset=k,native=x,python=y))
            n[t["batch"]]+=1
    jsonl(out/"failed.jsonl.gz",failures)
    return dict(runs=n,errors=len(failures),quarantined=len({f["id"] for f in failures}))


if __name__=="__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        command(capture,__doc__)
    else:
        command(replay,__doc__)
