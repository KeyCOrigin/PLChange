"""Shortlist at most eight first actions. Check joint ambiguity without building a tree."""
from heapq import nsmallest
from itertools import combinations

from .strategy import encode_options
from .screen import inspect


def preview(bank,width,*,limit=8,compress=True,details=None,certified=False):
    info={} if details is None else details
    f=inspect(bank,width,details=info,compress=compress)
    if not limit or (f["reason"]!="potential" and not (certified and f["reason"]=="deep")):
        return f
    best=info["best"]
    pairs=info["pairs"]
    first=[]
    work=f["work"]
    ceiling=f.get("upper")
    if certified:
        # Equal separation masks never need to be paid twice in a fixed plan.
        # Length 1 or 2 is covered exhaustively. Longer schedules pay for at least
        # three distinct nonempty signatures, even if those three do not suffice.
        cheapest=nsmallest(3,(v[0] for mask,v in best.items() if mask))
        work+=len(best)
        if len(cheapest)==3:
            ceiling=sum(cheapest) if ceiling is None else min(ceiling,sum(cheapest))
        if certified=="triples" and len(cheapest)==3 and sum(cheapest)==ceiling:
            # At most C(8,3) subsets. A triple we skip must include the ninth
            # cheapest signature or a more expensive one. Length >=4 pays four.
            entries=nsmallest(9,((v[0],m) for m,v in best.items() if m))
            work+=len(best)
            full=(1<<len(pairs))-1
            floors=[] if "upper" not in f else [f["upper"]]
            for (a,x),(b,y),(c,z) in combinations(entries[:8],3):
                work+=1
                if x|y|z==full:
                    floors.append(a+b+c)
            if len(entries)==9:
                floors.append(entries[0][0]+entries[1][0]+entries[8][0])
            if len(entries)>=4:
                floors.append(sum(v for v,_ in entries[:4]))
            ceiling=min(floors)
        if ceiling is None:
            raise ValueError("Incomplete covering family")
        f=dict(f,fixed_floor=ceiling)
        if f["lower"]>=ceiling:
            return dict(f,work=work,reason="insufficient_margin",gap=0)
    for mask,(cost,_,key) in best.items():
        left=[v for i,v in enumerate(info["minimum"]) if not mask>>i&1]
        work+=len(pairs)
        if left and cost+max(left)<ceiling:
            first.append((cost+max(left),cost,key))
    trial=ceiling
    examined=[]
    for optimism,cost,key in sorted(first)[:limit]:
        if optimism>=trial:
            break
        name,view=key.rsplit(":",1)
        groups=bank[name][1]
        support={}
        for version,group in enumerate(groups):
            for stage,codes in enumerate(encode_options(group,width,int(view))):
                work+=len(codes)
                for code in codes:
                    support[code]=support.get(code,0)|(1<<(version*width+stage))
        worst=0
        blocker=None
        next_test={}
        for state in sorted(set(support.values())):
            missed=sum(1<<i for i,(a,b) in enumerate(pairs) if state>>a&1 and state>>b&1)
            work+=len(pairs)
            if missed:
                work+=len(best)
                second,_,action=min((v for b,v in best.items() if b&missed==missed),
                                    default=(trial,None,None))
                next_test[state]=action
                worst=max(worst,second)
                if cost+worst>=trial:
                    blocker=state
                    break
        examined.append(dict(test=key,reports=len(support),blocked=blocker,
                             estimate=cost+worst if blocker is None else None))
        if blocker is None:
            if cost+worst<trial:
                info["witness"]=(key,sorted(set(support.values())),next_test)
                trial=cost+worst
    return dict(f,reason="branch" if trial<ceiling else "no_preview",
                optimistic_gap=f["gap"],gap=ceiling-trial,examined=examined,
                candidates=len(first),work=work)
