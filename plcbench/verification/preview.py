"""Shortlist at most eight first actions. Check joint ambiguity without building a tree."""
from ..verification.strategy import encode_options
from .screen import inspect


def preview(bank,width,*,limit=8,compress=True,details=None):
    info={} if details is None else details
    f=inspect(bank,width,details=info,compress=compress)
    if not limit or f["reason"]!="potential":
        return f
    best=info["best"]
    pairs=info["pairs"]
    first=[]
    work=f["work"]
    for mask,(cost,_,key) in best.items():
        left=[v for i,v in enumerate(info["minimum"]) if not mask>>i&1]
        work+=len(pairs)
        if left and cost+max(left)<f["upper"]:
            first.append((cost+max(left),cost,key))
    trial=f["upper"]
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
    return dict(f,reason="branch" if trial<f["upper"] else "no_preview",
                optimistic_gap=f["gap"],gap=f["upper"]-trial,examined=examined,
                candidates=len(first),work=work)
