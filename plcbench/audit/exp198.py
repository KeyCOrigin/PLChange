"""Drive the previously silent CASE machine. Remove only literal first clears in the counterfactual."""
from copy import deepcopy
from random import Random
import sys
from ..core.data import ROOT,read,write
from ..networks.native import build_networks
from ..networks.scanproof import clears,explore
from ..networks.timeline import run
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp196,exp197

BASE=ROOT/"evidence/198-clears"


def target():
    check_native(exp197.BASE/"result")
    row,=read_rows(exp197.BASE/"result/inactive.jsonl")
    t,=[t for t in exp169.tasks(exp196.BASE) if t["id"]==row["id"]]
    return t


def prepare(out):
    t=target()
    plan=explore(t)
    cert=clears(t["model"])
    loc=[n for n in t["sites"] if n["op"]=="call"]
    write(out/"proof.json",dict(targets=t["targets"],certificates=cert,locations=loc))
    write(out/"paths.json",plan)
    return dict(reg_states=len(plan["states"]),probes=plan["probes"],prefixes=len(plan["signals"]),
                certificates=len(cert))


def variants():
    t=target()
    m=t["model"]
    positions={r["position"] for r in clears(m)}
    alt=deepcopy(m)
    alt["ops"]=[n for i,n in enumerate(alt["ops"]) if i not in positions]
    return dict(projected=m,ablation=alt)


def jobs():
    check_native(BASE/"plan")
    prefixes=read(BASE/"plan/paths.json")["signals"]
    rng=Random(198)
    n=len(target()["inputs"])
    for i,signals in enumerate(prefixes):
        cold=[rng.randrange(1<<n) for _ in signals]
        for k,x in (("guided",signals),("random",cold)):
            for dt in (20,999,1000,4999,5000,5001,20000,20001):
                words=x+[x[-1]]*(40-len(x))
                yield dict(key=i,mode=k,dt=dt,signals=words,times=[j*dt for j in range(40)],cut=8)


def capture(out):
    nets=variants()
    rows=[]
    with build_networks(nets,flow=True) as (execute,build):
        for j in jobs():
            rows.append(dict(**j,paths={k:execute(k,j["signals"],j["times"],8,0) for k in nets}))
    write(out/"build.json",build)
    jsonl(out/"native.jsonl.gz",rows)
    return dict(trajectories=len(rows)*2)


def audit(out):
    check_native(BASE/"capture")
    rows=read_rows(BASE/"capture/native.jsonl.gz")
    errors=[]
    effects=[]
    receipts={}
    versions=variants()
    for j,r in zip(jobs(),rows,strict=True):
        if any(r[k]!=v for k,v in j.items()):
            raise ValueError("order")
        for k,m in versions.items():
            a=r["paths"][k]
            b,log=run(m,j,record=True)
            if a!=b:
                errors.append(dict(job=j,name=k,native=a,python=b))
            enabled=sorted({e[0] for s in log for e in s["events"] if e[1]})
            high=sorted({e[0] for s in log for e in s["events"] if e[3]})
            effects.append(dict(key=j["key"],mode=j["mode"],dt=j["dt"],variant=k,enabled=enabled,high=high))
            if k=="projected" and j["mode"]=="guided" and j["dt"]==20001:
                for e in enabled:
                    receipts.setdefault(e,dict(stage=e,job=j,trace=log))
    jsonl(out/"effects.jsonl.gz",effects)
    jsonl(out/"witnesses.jsonl.gz",receipts.values())
    jsonl(out/"errors.jsonl",errors)
    return dict(mismatches=len(errors),groups={k:dict(n=len(v),excited=sum(bool(t["enabled"]) for t in v),
                stages=sorted({e for t in v for e in t["enabled"]}),expired=sum(bool(t["high"]) for t in v),
                high=sorted({e for t in v for e in t["high"]}))
                for k,v in grouped(effects,lambda r:r["variant"]+"."+r["mode"]).items()})


if __name__=="__main__":
    if sys.argv[1] in ("--prepare","--native"):
        command(prepare if sys.argv.pop(1)=="--prepare" else capture,__doc__)
    else:
        command(audit,__doc__)
