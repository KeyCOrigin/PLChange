"""Matched warm-up versus external events. Replay two possible arrival orders, all reset targets."""
from itertools import product
import sys
from ..core.data import ROOT
from ..external import inject
from ..networks.timeline import run,channel
from ..networks.native import build_networks
from ..chooser import choose
from ..verification.routing import verify
from ..verification.portfolio import split
from .common import command,jsonl,read_rows,grouped
from . import exp169,exp219,exp229
from .exp97 import check_native

BASE=ROOT/"evidence/230-events"


def inputs():
    check_native(exp229.BASE/"result")
    tasks={t["id"]:t for t in exp169.tasks(exp219.BASE)}
    for r in read_rows(exp229.BASE/"result/linked.jsonl"):
        if not r["actions"]:
            continue
        t=tasks[r["id"]]
        a,=r["actions"]
        assert not t["inputs"] and len(t["targets"])==2
        yield t,a,{pos:inject(t,a,pos) for pos in ("before","after")}


def jobs(action):
    for cut,dt in product((8,16,32,64,128),(20,50,100,125,200,250,400,500,750,1000,1500,2000,4500)):
        for offset in sorted({-1,0,cut//4,cut//2,cut-2,cut-1,cut}):
            value=1 if action["kind"]=="hmi" else 3
            yield dict(cut=cut,dt=dt,event=offset,signals=[value if k==offset else 0 for k in range(cut+8)],
                       times=[dt*k for k in range(cut+8)])


def capture(out):
    rows=[]
    builds=[]
    for t,action,models in inputs():
        with build_networks(models,flow=True) as (execute,meta):
            builds.append(dict(meta,id=t["id"]))
            for j in jobs(action):
                paths={pos:[execute(pos,j["signals"],j["times"],j["cut"],mask) for mask in (0,1,2)]
                       for pos in models}
                rows.append(dict(id=t["id"],cut=j["cut"],event=j["event"],dt=j["dt"],paths=paths))
    jsonl(out/"builds.jsonl",builds)
    jsonl(out/"native.jsonl.gz",rows)
    return dict(jobs=len(rows),paths=len(rows)*6)


def replay(out):
    check_native(BASE/"capture")
    raw=iter(read_rows(BASE/"capture/native.jsonl.gz"))
    errors=[]
    rows=[]
    for t,a,models in inputs():
        for j in jobs(a):
            r=next(raw)
            assert r["id"]==t["id"] and all(r[k]==j[k] for k in ("cut","dt","event"))
            for pos,m in models.items():
                for idx,site in enumerate((None,0,1)):
                    actual=run(m,j,site)
                    if actual!=r["paths"][pos][idx]:
                        errors.append(dict(id=t["id"],pos=pos,site=site,job=j,actual=actual))
                    if j["event"]<0:
                        assert actual==run(t["model"],j,site)
            rows.append(dict(id=t["id"],unit=t["unit"],kind=a["kind"],changed=r["paths"]["before"]!=r["paths"]["after"],
                             cut=j["cut"],dt=j["dt"],event=j["event"]))
    assert not next(raw,None)
    jsonl(out/"effects.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",errors)
    return dict(mismatches=len(errors),jobs=len(rows),order_effect=sum(r["changed"] for r in rows))


def bank(raw,mode,shift):
    b={}
    for r in raw:
        dt,cut=r["dt"],r["cut"]
        j=dict(cut=8,times=[dt*k for k in range(cut-8,cut+8)])
        paths=[[channel(p[-16:],shift) for p in r["paths"][name]] for name in ("before","after")]
        g=[[x] for x in paths] if mode=="stable" else [paths]
        b[f'{cut}_{dt}_{r["event"]}']=[j,g]
    return b


def audit(out):
    check_native(BASE/"result")
    from ..core.data import read
    assert read(BASE/"result/summary.json")["mismatches"]==0
    rows=[]
    for t,a,_ in inputs():
        alljobs=[r for r in read_rows(BASE/"capture/native.jsonl.gz") if r["id"]==t["id"]]
        for limit,events,mode,shift in product((8,16,32,64,128),(False,True),("stable","vary"),(0,4)):
            subset=[r for r in alljobs if (events or r["event"]<0) and r["cut"]<=limit]
            b=bank(subset,mode,shift)
            c,p=choose(b,2)
            verify(b,2,p["hidden"]["plans"])
            if mode=="stable":
                for u,v in zip(split(b),p["seen"],strict=True):
                    verify(u,2,v["plans"])
            rows.append(dict(id=t["id"],unit=t["unit"],kind=a["kind"],limit=limit,events=events,mode=mode,
                             view="end" if not shift else "event",n=len(b),decision=c,proof=p))
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"unresolved.jsonl",(dict(unit=r["unit"],events=r["events"],mode=r["mode"],limit=r["limit"],
                                      view=r["view"],pair=r["proof"]["hidden"]["plans"]["fixed"]["pair"])
                                    for r in rows if r["decision"]["status"]!="planned"))
    return {k:dict(n=len(v),solved=sum(r["decision"]["status"]=="planned" for r in v),
                   best=min([r["decision"]["price"] for r in v if r["decision"]["status"]=="planned"] or [None]))
            for k,v in grouped(rows,lambda r:r["kind"]+"."+("event" if r["events"] else "none")+"."+r["mode"]).items()}


if __name__=="__main__":
    flag=next((k for k in ("--native","--audit") if k in sys.argv),None)
    if flag:
        sys.argv.remove(flag)
    command({"--native":capture,"--audit":audit,None:replay}[flag],__doc__)
