"""Matched logger experiment. Locate the error before or after the event latch."""
from collections import Counter
from itertools import combinations
from ..core.data import ROOT,read
from ..chooser import choose
from ..verification.portfolio import split,decide
from ..verification.routing import verify
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from . import exp233,exp235

BASE=ROOT/"evidence/236-logger"


def latch(p,length,erase=None):
    suffix=[(v&3) if i!=erase else 0 for i,v in enumerate(p[-8:])]
    data=[]
    for j in range(8):
        b=0
        for v in suffix[max(0,j-length+1):j+1]:
            b|=v
        data.append(str(b))
    return "0"*8+"".join(data)


def banks():
    check_native(exp235.BASE/"capture")
    check_native(exp235.BASE/"result")
    assert not read(exp235.BASE/"result/summary.json")["failures"]
    raw=read_rows(exp235.BASE/"capture/paths.jsonl.gz")
    dt=exp235.inputs()["task"]["us"]//1000
    for modes in (("manual",),("before","after")):
        for d in (6,8):
            for length in (1,2,3,4,8):
                bank={}
                erase={}
                for (start,close),v in grouped(raw,lambda t:(t["start"],t["close"])).items():
                    key=f"{start}_{int(close)}"
                    j=dict(cut=8,times=[i*dt for i in range(start+d-8,start+d+8)])
                    groups=[[r for r in v if r["mode"] in modes and r["delay"]==lag] for lag in (0,d)]
                    bank[key]=[j,[[[latch(p,length) for p in r["paths"]] for r in group] for group in groups]]
                    erase[key]=[[[{latch(p,length,i) for i in [None,*range(8)]} for p in r["paths"]]
                                 for r in group] for group in groups]
                yield dict(modes=modes,delay=d,hold=length),exp233.add_control(bank),erase


def run(out):
    rows=[]
    witnesses=[]
    for meta,b,erase in banks():
        t,p=choose(b,3)
        verify(b,3,p["hidden"]["plans"])
        for s,u in zip(p["seen"],split(b),strict=True):
            verify(u,3,s["plans"])
        # Even with a known phase and perfect downstream reads, can erasure hide a reset?
        pairs=[]
        for phase in range(2):
            for a,c in combinations(range(3),2):
                common={}
                for tag,v in erase.items():
                    words=set.union(*(x[a] for x in v[phase]))&set.union(*(x[c] for x in v[phase]))
                    if not words:
                        break
                    common[tag]=min(words)
                else:
                    pairs.append([phase,a,c])
                    witnesses.append(dict(meta=meta,phase=phase,pair=[a,c],common=common))
        rows.append(dict(meta,decision=t,expensive=decide(p,5000),proof=p,lost=pairs))
    jsonl(out/"verified.jsonl.gz",rows)
    jsonl(out/"dropout.jsonl.gz",witnesses)
    jsonl(out/"failed.jsonl",[dict({k:r[k] for k in ("modes","delay","hold")},reason="overlap")
                             for r in rows if r["decision"]["status"]!="planned"])
    return {str(k):dict(n=len(v),routes=Counter(t["decision"].get("method","unresolved") for t in v),
                        expensive=Counter(t["expensive"].get("method","unresolved") for t in v),
                        lost=sum(bool(t["lost"]) for t in v))
            for k,v in grouped(rows,lambda r:r["hold"]).items()}


if __name__=="__main__":
    command(run,__doc__)
