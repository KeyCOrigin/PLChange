"""Narrow sufficient condition for a TON being cleared on every scan before positive-PT work."""
from collections import deque
from itertools import combinations
from .timeline import run


def walk(seq):
    for n in seq:
        yield n
        if n[0] in ("if","case"):
            for _,sub in n[-2]:
                yield from walk(sub)
            yield from walk(n[-1])


def clears(m):
    """Only certify literal unconditional first invocations. Require an explicit invariant PT on every call."""
    written={n[1] for n in walk(m["ops"]) if n[0]=="set"}|set(m["ports"])
    def preset(e):
        if e and e[0]=="const" and e[2]=="time":
            return e[1]
        if e and e[0]=="v" and e[1] not in written and m["types"][e[1]]=="time":
            return m["first"][e[1]]
        return 0
    result=[]
    for k,kind in enumerate(m["stages"]):
        if kind!="ton":
            continue
        calls=[n for n in walk(m["ops"]) if n[:2]==["call",k]]
        if not calls or calls[0][2]!=["const",0,"bool"]:
            continue
        minimum=min(preset(n[3]) for n in calls)
        if minimum<=0:
            continue
        pos=next((i for i,n in enumerate(m["ops"]) if n is calls[0]),None)
        if pos is not None:
            result.append(dict(stage=k,position=pos,minimum_pt=minimum,calls=len(calls)))
    return result


def explore(t,steps=32,budget=96):
    """Search prefixes by carried state. The visited key is a heuristic, never a reachability proof."""
    m=t["model"]
    regs=[t["fields"].index(k) for k in t["carried"]]
    words=[sum(1<<i for i in c) for n in range(3) for c in combinations(range(len(m["ports"])),n)]
    queue=deque([[]])
    seen={tuple(m["first"][i] for i in regs)}
    examples={}
    probes=0
    while queue and len(seen)<=budget:
        prefix=queue.popleft()
        if len(prefix)>=steps:
            continue
        for x in words:
            signals=prefix+[x]
            j=dict(signals=signals,times=[20*k for k in range(len(signals))],cut=8)
            _,log=run(m,j,record=True)
            probes+=1
            tail=log[-1]
            state=tuple(tail["values"][i] for i in regs)
            active=tuple(sorted({e[0] for e in tail["events"] if e[1]}))
            examples.setdefault((state,active),signals)
            if state not in seen and len(seen)<budget:
                seen.add(state)
                queue.append(signals)
    return dict(probes=probes,states=sorted(seen),signals=list(examples.values()))
