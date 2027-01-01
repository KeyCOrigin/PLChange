"""Full-report separability with independent bounded error before ET thresholding and bit errors after."""
from collections import Counter
from itertools import combinations
from ..core.data import ROOT
from ..networks.flow import TIMED
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp265

BASE=ROOT/"evidence/266-band"
PAIRS=[(i,j) for i,j in combinations(range(6),2) if i%3!=j%3]


def interval(samples,dt,twice,noise):
    """All bounds in 1/20 of one scan. Clip the lower ET endpoint at zero."""
    lower=upper=0
    for i,v in enumerate(samples):
        if 20*v-noise*dt>=10*twice*dt:
            lower|=1<<i
        if 20*v+noise*dt>=10*twice*dt:
            upper|=1<<i
    return lower,upper


def decode(bank,ages,stage):
    for tag,(_,groups) in bank.items():
        levels=[]
        samples=[]
        for lag,group in zip((0,6),groups,strict=True):
            raw=ages[tag,lag]
            for path,et in zip(group[0][1:],raw[1:]+[raw[0]],strict=True):
                levels.append(sum(int(s)<<(3*i) for i,s in enumerate(path[-8:])))
                samples.append(et[stage])
        yield tag,[(levels[i]^levels[j]).bit_count() for i,j in PAIRS],samples


def margin(data,dt,twice,noise):
    maxima=[-1]*len(PAIRS)
    tags=[None]*len(PAIRS)
    for tag,gaps,samples in data:
        masks=[interval(row,dt,twice,noise) for row in samples]
        for k,(i,j) in enumerate(PAIRS):
            a,b=masks[i]
            x,y=masks[j]
            distance=gaps[k]+((a&~y)|(x&~b)).bit_count()
            if distance>maxima[k]:
                maxima[k]=distance
                tags[k]=tag
    hidden=min(maxima)
    known=min(v for v,(i,j) in zip(maxima,PAIRS,strict=True) if i//3==j//3)
    return dict(hidden=hidden,known=known,maxima=maxima,tests=tags)


def run(out):
    check_native(exp265.BASE/"result")
    old={t["id"]:t for t in read_rows(exp265.BASE/"result/optimal.jsonl")}
    tests={(t["id"],t["sensor"]["stage"],t["sensor"]["threshold"]):t["decision"]
           for t in read_rows(exp265.BASE/"result/trials.jsonl.gz") if t["sensor"]["hold"]==1}
    rows=[]
    for meta,t,b,ages in exp265.sources():
        for stage,ty in enumerate(t["model"]["stages"]):
            if ty not in TIMED:
                continue
            data=list(decode(b,ages,stage))
            for twice in [*range(1,19),64]:
                prev=25
                for noise in (0,1,5,10):
                    v=margin(data,meta["dt"],twice,noise)
                    assert v["known"]<=prev
                    prev=v["known"]
                    if not noise and twice in (2,6,16,64):
                        ref=tests.pop((t["id"],stage,meta["dt"]*twice//2))
                        assert (ref["status"]=="planned")==(v["known"]>=3)
                    rows.append(dict(id=t["id"],stage=stage,twice=twice,noise=noise,**v))
    assert not tests
    jsonl(out/"margins.jsonl.gz",rows)
    stable=[]
    for k,t in old.items():
        sensor=t["sensor"]
        if not sensor:
            continue
        assert sensor["threshold"]==3*t["dt"] and sensor["hold"]==1
        v=[r for r in rows if r["id"]==k and r["stage"]==sensor["stage"]]
        for noise in (0,1,5,10):
            viable={str(e):[r["twice"]/2 for r in v if r["noise"]==noise and r["known"]>2*e] for e in (0,1,2)}
            stable.append(dict(id=k,batch=t["batch"],group=t["cohort"],outcome=t["outcome"],noise=noise,steps=viable))
    jsonl(out/"bands.jsonl",stable)
    jsonl(out/"failed.jsonl",[x for x in stable if 3 not in x["steps"]["1"]])
    return dict(grid=len(rows),rescued={k:{str(n):{str(x):sum(x in r["steps"]["1"] for r in sub)
                 for x in (1,2,2.5,3,4,5,8)} for n,sub in grouped(v,lambda r:r["noise"]).items()}
                for k,v in grouped([r for r in stable if r["outcome"]=="rescued"],lambda r:r["batch"]).items()})


if __name__=="__main__":
    command(run,__doc__)
