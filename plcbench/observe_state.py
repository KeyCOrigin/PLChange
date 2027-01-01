"""Finite candidate state probes and Hamming-robust minimum extra samples."""
from copy import deepcopy
from itertools import combinations
from .networks.scanproof import walk
from .networks.flow import const


def predicates(m):
    i=m["register"]
    if i is None or m["types"][i]!="int":
        return []
    labels=set()
    for n in walk(m["ops"]):
        if n[:2]==["case",["v",i]]:
            labels.update(k for vs,_ in n[2] for k in vs)
    return sorted(labels-{m["first"][i]})


def instrument(model,level,job,site):
    """Use the native register readout as an independent comparator. Inject the real reset before code."""
    if level not in predicates(model) or len(model["stages"])!=1 or site not in (0,1):
        raise ValueError("unsupported_probe")
    m=deepcopy(model)
    target=m["register"]
    extra=len(m["types"])
    if len(m["ports"])>=10:
        raise ValueError("no_room")
    m["types"]+=["bool","bool"]
    m["first"]+=[0,0]
    m["ops"].insert(0,["if",[[["v",extra],[["set",target,const(m["first"][target])]]]],[]])
    m["ops"].append(["set",extra+1,["=",["v",target],const(level)]])
    m["register"]=extra+1
    bit=1<<len(m["ports"])
    m["ports"].append(extra)
    signals=[x|(bit if site==1 and i==job["cut"] else 0) for i,x in enumerate(job["signals"])]
    return m,dict(job,signals=signals),1 if site==0 else 0


def minimum(observations,flips=1):
    """Binary site labels. Each pair of possible nuisance values must be separated."""
    if type(flips)!=int or flips<0 or not observations:
        raise ValueError("error_budget")
    need=2*flips+1
    pairs=[(a[0]^b[0],a[1]^b[1]) for a,_ in observations for _,b in observations]
    if min(x.bit_count()+y.bit_count() for x,y in pairs)<need:
        return None
    for n in range(9):
        for selected in combinations(range(8),n):
            mask=sum(1<<i for i in selected)
            d=min(x.bit_count()+(mask&y).bit_count() for x,y in pairs)
            if d>=need:
                return dict(n=n,mask=mask,samples=list(selected),distance=d)
    raise ValueError("mask search")


def disjoint(observations,mask,flips):
    """Independent replay by enumerating each corrupted code, not by a distance test."""
    support=[set(),set()]
    bits=list(range(8))+[8+i for i in range(8) if mask>>i&1]
    changes=[sum(1<<i for i in subset) for k in range(flips+1) for subset in combinations(bits,k)]
    for v in observations:
        for i,(base,extra) in enumerate(v):
            word=base|((mask&extra)<<8)
            support[i].update(word^x for x in changes)
    return not support[0]&support[1]
