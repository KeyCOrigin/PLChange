"""A policy must survive all five clocks. No oracle chooses a different test after seeing the clock."""
from collections import Counter
from ..core.data import ROOT,read
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native
from . import exp236,exp245,exp246,exp267

BASE=ROOT/"evidence/268-robust"


def encode(r,end,th):
    paths=[]
    for q,ages in zip(r["q"],r["elapsed"],strict=True):
        values=[(x&1)|(((x>>end)&1)<<1) for x in q]
        a=exp236.latch(values,3)
        paths.append("0"*8+"".join(str(int("0145"[int(k)])+2*int(v>=th))
                                    for k,v in zip(a[-8:],ages,strict=True)))
    return paths+[paths[0]]


def bank(records,t,patterns,threshold):
    b={}
    end=len(t["targets"])-1
    dt=exp245.clock(t)[0]*(11 if len(patterns)>1 else 10)//10
    for (start,w,pulse),v in grouped(records,lambda r:tuple(r["action"][k] for k in ("start","word","pulse"))).items():
        groups=[]
        for lag in (0,6):
            rows=[r for r in v if r["action"]["lag"]==lag and r["pattern"] in patterns]
            assert len(rows)==len(patterns) and {r["pattern"] for r in rows}==set(patterns)
            groups.append([encode(r,end,threshold) for r in rows])
        j=dict(times=[i*dt for i in range(start-2,start+14)],cut=8)
        b[f"{start}_{w}_{int(pulse)}"]=[j,groups]
    return b


def run(out):
    check_native(exp267.BASE/"capture")
    check_native(exp267.BASE/"result")
    if read(exp267.BASE/"result/summary.json")["failures"]:
        raise ValueError("native disagreement")
    raw=grouped(read_rows(exp267.BASE/"capture/paths.jsonl.gz"),lambda r:r["id"])
    rows=[]
    for t,stage in exp267.selection():
        dt=exp245.clock(t)[0]
        for twice in (5,6,7):
            for patterns in (("nominal",),tuple(exp267.PATTERNS)):
                b=bank(raw[t["id"]],t,patterns,dt*twice//2)
                result=exp246.judge(b)
                rows.append(dict(id=t["id"],batch=t["batch"],stage=stage,twice=twice,mode=t["mode"],
                                 clocks=len(patterns),**result))
    jsonl(out/"verified.jsonl.gz",rows)
    jsonl(out/"failures.jsonl",[dict(id=r["id"],clocks=r["clocks"],twice=r["twice"],
           rival=r["proof"]["hidden"]["plans"]["fixed"]["pair"]) for r in rows if
           r["decision"]["status"]!="planned"])
    return {k:dict(n=len(v),solved={str(steps/2):Counter(t["decision"].get("method","unresolved")
                   for t in group) for steps,group in grouped(v,lambda t:t["twice"]).items()})
            for k,v in grouped(rows,lambda r:r["batch"]+"."+str(r["clocks"])).items()}


if __name__=="__main__":
    command(run,__doc__)
