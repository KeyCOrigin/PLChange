"""Deterministic local port tests. No oracle-based pruning or hand location hints."""
from random import Random
from .chains import signature


def times_in(seq):
    if len(seq)==3 and seq[0]=="const" and seq[2]=="time":
        yield seq[1]
    for n in seq:
        if isinstance(n,list):
            yield from times_in(n)


def actions(m):
    pt=set(times_in(m["ops"]))
    pt.update(x for x,t in zip(m["first"],m["types"],strict=True) if t=="time")
    pt=sorted(pt-{0})
    periods=[20]
    for p in sorted({pt[0],pt[-1],pt[len(pt)//2]} if pt else {}):
        periods.extend([max(2,(p+2)//3),max(2,p),max(2,p//6+1)])
    periods=list(dict.fromkeys(periods))
    n=len(m["ports"])
    last=(1<<n)-1
    words=[0,last]+[1<<i for i in range(n)]+[last^(1<<i) for i in range(n)]
    patterns=[[x]*16 for x in dict.fromkeys(words)]
    for x in dict.fromkeys(words):
        patterns.append([x]*7+[last^x]*9)
        patterns.append([x]*10+[0]*6)
    rng=Random(174)
    for _ in range(6):
        patterns.append([rng.randrange(last+1) for _ in range(16)])
    patterns=list(dict.fromkeys(map(tuple,patterns)))
    seen=set()
    # Vary the signal pattern with period, then rotate until the cap.
    for k in range(len(patterns)):
        for i,p in enumerate(periods):
            signals=list(patterns[(i+k)%len(patterns)])
            times=[j*p for j in range(16)]
            tag=signature([signals,times])
            if tag in seen:
                raise ValueError("duplicate test")
            seen.add(tag)
            yield dict(probe=tag,signals=signals,times=times,cut=8)
            if len(seen)>=48:
                return
