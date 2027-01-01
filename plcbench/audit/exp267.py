"""Perturb actual simulation times on the twelve post-hoc rescues. Preserve the selected stage."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..elapsed import native
from ..networks.native import build_networks
from ..networks.timeline import run
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp245,exp264,exp265

BASE=ROOT/"evidence/267-jitter"
PATTERNS={"nominal":(10,),"fast":(9,),"slow":(11,),"alternating":(9,11),"opposite":(11,9)}


def selection():
    check_native(exp265.BASE/"result")
    items={t["id"]:t for t in exp264.cases()}
    for r in read_rows(exp265.BASE/"result/optimal.jsonl"):
        if r["outcome"]=="rescued":
            yield items[r["id"]],r["sensor"]["stage"]


def jobs(t):
    dt,_=exp245.clock(t)
    assert dt%10==0
    for a in exp245.actions(t):
        base=exp245.job(t,a)
        for name,pattern in PATTERNS.items():
            stamps=[0]
            for i in range(len(base["times"])-1):
                stamps.append(stamps[-1]+dt*pattern[i%len(pattern)]//10)
            yield a,name,dict(base,times=stamps)


def capture(out):
    items=list(selection())
    models={t["id"]:t["model"] for t,stage in items}
    records=[]
    with native(models) as (ages,m1),build_networks(models,flow=True) as (execute,m2):
        for t,stage in items:
            for a,name,j in jobs(t):
                q=[]
                elapsed=[]
                for k in exp245.sites(t):
                    values=execute(t["id"],j["signals"],j["times"],j["cut"],0 if k is None else 1<<k)
                    q.append(values[-8:])
                    elapsed.append(ages(t["id"],j,k)[stage])
                records.append(dict(id=t["id"],action=a,pattern=name,q=q,elapsed=elapsed))
    jsonl(out/"builds.jsonl",[m1,m2])
    jsonl(out/"paths.jsonl.gz",records)
    return dict(models=len(items),runs=len(records)*3)


def replay(out):
    check_native(BASE/"capture")
    rows=read_rows(BASE/"capture/paths.jsonl.gz")
    failures=[]
    counts=Counter()
    grid=((t,s,a,p,j) for t,s in selection() for a,p,j in jobs(t))
    for r,(t,s,a,p,j) in zip(rows,grid,strict=True):
        assert (t["id"],a,p)==(r["id"],r["action"],r["pattern"])
        for k,q,x in zip(exp245.sites(t),r["q"],r["elapsed"],strict=True):
            v=run(t["model"],j,k)[-8:]
            y=exp264.expected(t["model"],j,k)[s]
            counts[t["batch"]]+=1
            if v!=q or x!=y:
                failures.append(dict(id=t["id"],pattern=p,action=a,reset=k,expected=[v,y],actual=[q,x]))
    jsonl(out/"failures.jsonl.gz",failures)
    return dict(runs=counts,failures=len(failures))


if __name__=="__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        command(capture,__doc__)
    else:
        command(replay,__doc__)
