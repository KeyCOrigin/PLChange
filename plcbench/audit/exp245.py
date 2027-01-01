"""Predefined time grid, two reset targets and one intact control, checked on two runtimes."""
from collections import Counter
from subprocess import CalledProcessError
import sys
from ..core.data import ROOT
from ..networks.native import build_networks
from ..networks.timeline import run
from ..networks.trials import times_in
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp244

BASE=ROOT/"evidence/245-timing"


def clock(t):
    roots=t["task"]
    if len(roots)==1 and roots[0]["us"] and roots[0]["us"]%1000==0 and 1000<=roots[0]["us"]<=1_000_000:
        return roots[0]["us"]//1000,"task"
    return 20,"assumed"


def actions(t):
    dt,_=clock(t)
    m=t["model"]
    pt=set(times_in(m["ops"]))|{v for v,ty in zip(m["first"],m["types"],strict=True) if ty=="time"}
    scales=sorted({(p+dt-1)//dt for p in pt if p>0})
    starts={8,16,32,64}
    for x in (scales[:2]+scales[-1:]):
        starts.update(i for i in (x-1,x,x+1) if 8<=i<=1024)
    high=(1<<len(m["ports"]))-1
    for start in sorted(starts):
        words=list(dict.fromkeys([0,high]+[1<<j for j in range(min(len(m["ports"]),4))]))
        for word in words:
            for pulse in ([False,True] if word else [False]):
                for lag in (0,6):
                    yield dict(start=start,word=word,pulse=pulse,lag=lag)


def job(t,a):
    dt,_=clock(t)
    cut=a["start"]+a["lag"]
    return dict(cut=cut,times=[dt*i for i in range(cut+8)],
                signals=[a["word"]]+[0 if a["pulse"] else a["word"]]*(cut+7))


def sites(t):
    return [None,0,len(t["targets"])-1]


def capture(out,source):
    cases=exp244.cases(source)
    records=[]
    builds=[]
    def build(items):
        try:
            with build_networks({t["id"]:t["model"] for t in items},flow=True) as (execute,meta):
                builds.append(dict(meta,ids=[t["id"] for t in items]))
                for t in items:
                    for a in actions(t):
                        j=job(t,a)
                        v=[execute(t["id"],j["signals"],j["times"],j["cut"],0 if k is None else 1<<k)
                           for k in sites(t)]
                        records.append(dict(id=t["id"],action=a,paths=v))
        except (CalledProcessError,ValueError) as exc:
            if len(items)>1:
                for t in items:
                    build([t])
            else:
                records.append(dict(id=items[0]["id"],error=type(exc).__name__))
    for i in range(0,len(cases),6):
        build(cases[i:i+6])
    jsonl(out/"builds.jsonl",builds)
    jsonl(out/"paths.jsonl.gz",records)
    return dict(cases=len(cases),runs=3*sum("paths" in r for r in records),failed=sum("error" in r for r in records))


def replay(out,source,base):
    check_native(base/"capture")
    rows=grouped(read_rows(base/"capture/paths.jsonl.gz"),lambda t:t["id"])
    failures=[]
    summary=[]
    for t in exp244.cases(source):
        paths=rows.pop(t["id"])
        dt,clock_source=clock(t)
        count=len(failures)
        n=0
        if "error" in paths[0]:
            failures.extend(paths)
        else:
            for a,r in zip(actions(t),paths,strict=True):
                assert a==r["action"]
                j=job(t,a)
                for k,v in zip(sites(t),r["paths"],strict=True):
                    n+=1
                    try:
                        ans=run(t["model"],j,k)
                    except (ValueError,ArithmeticError) as exc:
                        ans=str(exc)
                    if v!=ans:
                        failures.append(dict(id=t["id"],action=a,reset=k,python=ans,native=v))
        summary.append(dict(id=t["id"],dt=dt,clock=clock_source,sites=sites(t),runs=n,
                            errors=len(failures)-count,group=t["cohort"]))
    assert not rows
    jsonl(out/"failures.jsonl.gz",failures)
    jsonl(out/"agreement.jsonl",summary)
    return dict(cases=len(summary),clock=Counter(t["clock"] for t in summary),
                runs=sum(t["runs"] for t in summary),quarantined=sum(t["errors"]>0 for t in summary),errors=len(failures))


def main(source,base):
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        command(lambda out:capture(out,source),__doc__)
    else:
        command(lambda out:replay(out,source,base),__doc__)


if __name__=="__main__":
    main(exp244.BASE,BASE)
