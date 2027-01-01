"""Pre-solve screening on clean traces. No response catalogue, planner or labels from a run."""
from functools import lru_cache
from itertools import combinations

from .priced import STANDARD,masks,price


@lru_cache(maxsize=8192)
def pack(s,width):
    """Reserved high byte is the sink, in scan order from low to high."""
    if len(s)!=8:
        raise ValueError("Expected eight scans")
    return sum(((int(x,16)>>j)&1)<<(j*8+i) for i,x in enumerate(s) for j in range(width))


def separations(bank,width,nominal=False,sink=False,compress=False):
    """Two radius-one Hamming balls are disjoint iff center distance exceeds two."""
    versions=len(next(iter(bank.values()))[1])
    n=width*versions
    if n>9 or versions<1:
        raise ValueError("Invalid version count")
    pairs=[(i,j) for i,j in combinations(range(n),2) if i%width!=j%width]
    best={}
    work=0
    fields=[0] if sink else masks(width)
    required=255<<(8*(width-1))
    seen=set()
    items=bank.items()
    if compress:
        items=sorted(items,key=lambda item:(item[1][0]["times"][-1],item[0]))
    for name,(job,groups) in items:
        if len(groups)!=versions or job["cut"]!=8 or len(job["times"])!=16:
            raise ValueError("Incompatible probe")
        worlds=[]
        for group in groups:
            if not group:
                raise ValueError("Empty clock support")
            suffixes={tuple(line[1:]) for line in (group[:1] if nominal else group)}
            work+=1 if nominal else len(group)
            for i in range(width):
                worlds.append({pack(row[i][8:],width) for row in suffixes})
                work+=len(suffixes)
        if compress:
            identity=tuple(map(frozenset,worlds))
            work+=len(worlds)
            if identity in seen:
                continue
            seen.add(identity)
        diffs=[{x^y for x in worlds[i] for y in worlds[j]} for i,j in pairs]
        work+=sum(len(worlds[i])*len(worlds[j]) for i,j in pairs)
        for mask in fields:
            bits=0
            for k,values in enumerate(diffs):
                work+=len(values)
                if all((v&(required|mask)).bit_count()>2 for v in values):
                    bits|=1<<k
            vector=(1,mask.bit_count(),job["times"][-1])
            item=price(vector,STANDARD),vector,f"{name}:{mask}"
            if bits not in best or item<best[bits]:
                best[bits]=item
    return pairs,best,work


def inspect(bank,width,*,nominal=False,sink=False,details=None,compress=False):
    """Estimate headroom. A large gap alone is not a proof of an adaptive win."""
    if not bank:
        return dict(reason="empty",work=0,actions=0,gap=0)
    pairs,best,work=separations(bank,width,nominal,sink,compress)
    if details is not None:
        details.update(pairs=pairs,best=best)
    full=(1<<len(pairs))-1
    out=dict(actions=len(bank),pairs=len(pairs),patterns=len(best),gap=0,
             worlds=width*len(next(iter(bank.values()))[1]),complete=not (nominal or sink))
    cheap=min(v[0] for v in best.values())
    single=best.get(full)
    if single and single[0]<=2*cheap:
        return dict(out,reason="single",work=work,key=single[2],value=single[0],vector=list(single[1]))
    per_pair=[]
    for i,pair in enumerate(pairs):
        work+=len(best)
        costs=[v[0] for a,v in best.items() if a>>i&1]
        if not costs:
            return dict(out,reason="blocked",work=work,pair=list(pair))
        per_pair.append(min(costs))
    if out["worlds"]==2:
        return dict(out,reason="single",work=work,key=single[2],value=single[0],vector=list(single[1]))
    upper=single[0] if single else None
    lower=None
    for a,x in best.items():
        # For each missed pair some first report leaves both possible.
        remaining=[c for j,c in enumerate(per_pair) if not a>>j&1]
        optimistic=x[0]+max(remaining,default=0)
        lower=optimistic if lower is None else min(lower,optimistic)
        work+=len(per_pair)
        for b,y in best.items():
            work+=1
            if a|b==full:
                candidate=x[0]+y[0]
                upper=candidate if upper is None else min(upper,candidate)
    if details is not None:
        details.update(minimum=per_pair)
    if upper is None:
        return dict(out,reason="deep",work=work,lower=lower)
    return dict(out,reason="potential" if upper>lower else "closed",work=work,
                lower=lower,upper=upper,gap=upper-lower)


def route(features,uses=1,fee=1):
    if type(uses)!=int or uses<1 or type(fee)!=int or fee<0:
        raise ValueError("Invalid cost parameters")
    # Estimated incremental search is a heuristic, never a safety certificate.
    extra=features.get("patterns",0)*(1<<features.get("worlds",0))
    return "feedback" if 1000*uses*features["gap"]>fee*extra else "fixed"
