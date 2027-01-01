"""Read selected CASE labels instead of collapsing all non-initial states. Targeted regression."""
import sys
from ..core.data import ROOT
from ..networks.native import build_networks
from ..networks.timeline import run
from ..observe_state import predicates,instrument,minimum,disjoint
from .common import command,jsonl,read_rows,grouped
from . import exp230
from .exp97 import check_native

BASE=ROOT/"evidence/231-probes"


def experiment():
    (t,a,models),=[x for x in exp230.inputs() if predicates(x[0]["model"])]
    jobs=list(exp230.jobs(a))
    return t,a,models,jobs,predicates(t["model"])


def capture(out):
    t,a,models,jobs,levels=experiment()
    nets={(pos,k):instrument(m,k,jobs[0],0)[0] for pos,m in models.items() for k in levels}
    rows=[]
    with build_networks({str(key):v for key,v in nets.items()},flow=True) as (execute,meta):
        for i,j in enumerate(jobs):
            for (pos,k),m in nets.items():
                for site in (0,1):
                    _,job,mask=instrument(models[pos],k,j,site)
                    trace=execute(str((pos,k)),job["signals"],job["times"],job["cut"],mask)
                    rows.append(dict(job=i,pos=pos,k=k,site=site,trace=trace))
    jsonl(out/"build.jsonl",[meta])
    jsonl(out/"traces.jsonl.gz",rows)
    return dict(paths=len(rows),jobs=len(jobs),labels=levels)


def pack(v):
    return sum(int(x)<<i for i,x in enumerate(v[-8:]))


def replay(out):
    check_native(BASE/"capture")
    t,a,models,jobs,levels=experiment()
    obs={}
    errors=[]
    for r in read_rows(BASE/"capture/traces.jsonl.gz"):
        idx,pos,site,k=r["job"],r["pos"],r["site"],r["k"]
        m=models[pos]
        trace,log=run(m,jobs[idx],site,record=True)
        extra=[int(x["values"][m["register"]]==k) for x in log]
        expected=[(x&~34)+34*y for x,y in zip(trace,extra,strict=True)]
        if r["trace"]!=expected:
            errors.append(dict(r,expected=expected))
        obs[idx,pos,site,k]=[pack([x>>1&1 for x in trace]),pack(extra)]
    jsonl(out/"errors.jsonl.gz",errors)
    if errors:
        raise ValueError("probe mismatch")
    rows=[]
    for i,j in enumerate(jobs):
        for k in levels:
            paths=[[obs[i,pos,s,k] for s in (0,1)] for pos in models]
            for noise in (0,1,2,3):
                choice=minimum(paths,noise)
                assert disjoint(paths,choice["mask"] if choice else 255,noise)==bool(choice)
                if choice and choice["n"] and noise<=1:
                    # A second minimality check for the winning cardinality by brute force on smaller masks.
                    assert not any(disjoint(paths,mask,noise) for mask in range(256)
                                   if mask.bit_count()==choice["n"]-1)
                rows.append(dict(job=i,level=k,cut=j["cut"],dt=j["dt"],event=j["event"],noise=noise,
                                 words=paths,probe=choice,price=1000+j["times"][-1]+20*choice["n"] if choice else None))
    jsonl(out/"probes.jsonl.gz",rows)
    jsonl(out/"masked.jsonl.gz",(r for r in rows if not r["probe"]))
    best={}
    for n,v in grouped(rows,lambda r:r["noise"]).items():
        valid=[r for r in v if r["probe"]]
        if valid:
            win=min(valid,key=lambda r:(r["price"],r["probe"]["n"],r["level"],r["job"]))
            best[n]=dict(cost=win["price"],level=win["level"],dt=win["dt"],cut=win["cut"],event=win["event"],
                         bits=win["probe"]["n"],mask=win["probe"]["mask"],valid=len(valid))
    return dict(mismatches=len(errors),best=best,without_event=sum(bool(r["probe"]) and r["event"]<0 for r in rows))


if __name__=="__main__":
    flag="--native" in sys.argv
    if flag:
        sys.argv.remove("--native")
    command(capture if flag else replay,__doc__)
