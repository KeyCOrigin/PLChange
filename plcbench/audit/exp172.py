"""Stress wide closures without removing any stage. Check effects of cutting each FB output."""
from copy import deepcopy
from random import Random
import sys
from ..networks.native import build_networks
from ..networks.timeline import run
from ..core.data import ROOT,write
from . import exp169,exp171
from .common import command,jsonl,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/172-line"


def control():
    t,=[t for t in exp169.tasks(exp171.BASE) if t["cohort"]=="wide"]
    assert not t["inputs"] and len(t["targets"])==10 and len(t["outputs"])==4
    return t


def interrupt(t,field):
    """Clamp the storage where a child writes an output, even inside nested arms."""
    m=deepcopy(t["model"])
    index=t["fields"].index(field)
    def visit(seq):
        edits=0
        for n in seq:
            if n[:2]==["set",index]:
                n[2]=["const",m["first"][index],m["types"][index]]
                edits+=1
            if n[0] in ("case","if"):
                edits+=visit(n[-1])+sum(visit(body) for _,body in n[-2])
        return edits
    assert visit(m["ops"])
    return m


def suite():
    rng=Random(172)
    for dt in (20,100,250,499,500,501,1000,2500,5000,60000):
        for jitter in (False,True):
            times=[0]
            for _ in range(511):
                times.append(times[-1]+dt+(rng.choice([-1,0,1]) if jitter else 0))
            yield dict(period=dt,jitter=jitter,times=times,signals=[0]*512,cut=256)


def capture(out):
    t=control()
    versions={"full":t["model"],**{k:interrupt(t,k) for k in t["outputs"]}}
    rows=[]
    with build_networks(versions,flow=True) as (execute,build):
        for i,j in enumerate(suite()):
            for k in versions:
                for r in ([None,*range(10)] if k=="full" else [None]):
                    a=execute(k,j["signals"],j["times"],j["cut"],0 if r is None else 1<<r)
                    rows.append(dict(job=i,reset=r,version=k,path=a))
    write(out/"build.json",build)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(traces=len(rows),scans=len(rows)*512)


def audit(out):
    t=control()
    check_native(BASE/"capture")
    rows=read_rows(BASE/"capture/paths.jsonl.gz")
    base={r["job"]:r["path"] for r in rows if r["version"]=="full" and r["reset"] is None}
    jobs=list(suite())
    diffs=[]
    failures=[]
    examples=[]
    for r in rows:
        i,k=r["job"],r["version"]
        m=t["model"] if k=="full" else interrupt(t,k)
        alt=run(m,jobs[i],r["reset"])
        if alt!=r["path"]:
            failures.append(dict(r,python=alt))
        if k=="full" and r["reset"] is None:
            continue
        for name,shift in (("end",0),("event",10)):
            delta=[(x^y)>>shift&1023 for x,y in zip(base[i],alt,strict=True)]
            hits=[j for j,d in enumerate(delta) if d]
            diffs.append(dict(job=i,version=k,reset=r["reset"],view=name,changes=len(hits),
                              sites=[j for j in range(10) if any(d>>j&1 for d in delta)],
                              first=hits[0] if hits else None))
            if hits and k!="full" and name=="event":
                examples.append(dict(job=i,field=k,first=hits[0],baseline=base[i][hits[0]],cut=alt[hits[0]]))
    jsonl(out/"diffs.jsonl.gz",diffs)
    jsonl(out/"failures.jsonl.gz",failures)
    jsonl(out/"witnesses.jsonl",examples)
    return dict(mismatches=len(failures),scenarios=len(base),repo=t["repo"],
                files=sorted({s["file"] for s in t["sites"]}),
                changed={k:{name:sum(d["version"]==k and d["view"]==name and d["changes"]>0
                                    for d in diffs) for name in ("event","end")} for k in t["outputs"]})


if __name__=="__main__":
    native="--native" in sys.argv
    if native:
        sys.argv.remove("--native")
    command(capture if native else audit,__doc__)
