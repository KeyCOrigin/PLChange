"""Optional three-step fallback. At most eight report families, 64 residual states and 3 tests."""
from functools import lru_cache
from itertools import combinations
from heapq import nsmallest

from .bounded import realize
from .campaign import response_sets
from .priced import STANDARD,add,price
from .preview import preview
from .screen import route
from .strategy import encode_options


def fallback(bank,width,uses=1,fee=1,*,tight=False,refine=False):
    memo={}
    f=preview(bank,width,details=memo,certified="triples")
    route(f,uses,fee)
    active=refine and f["reason"]=="branch"
    if (len(bank)>8 or not active and f["reason"] not in ("no_preview","insufficient_margin")
            or f["worlds"]<4):
        return realize(bank,width,uses,fee,f,memo)
    work=f["work"]
    best=memo["best"]
    if active:
        # Do not stop at a feasible two-step tree when a cheaper deeper path
        # is still possible. Even its cheapest depth-three leaf pays three tests.
        incumbent=f["fixed_floor"]-f["gap"]
        work+=len(best)
        if max(f["lower"],3*min(v[0] for v in best.values()))>=incumbent:
            return realize(bank,width,uses,fee,dict(f,work=work),memo)
    # The cheapest eight signatures form the shortlist. Account for every
    # unexamined family when bounding the fixed optimum, including the ninth.
    shortlist=nsmallest(9,((v,m) for m,v in best.items() if m))
    work+=len(best)
    full=(1<<len(memo["pairs"]))-1
    floors=[f["upper"]] if "upper" in f else []
    # Optional exact fixed lower bound for tiny alphabets. One and two
    # actions are already checked by inspect. Never expand a ninth family.
    small=tight and len(shortlist)<=8
    for count in (range(3,len(shortlist)+1) if small else (3,4)):
        for group in combinations(shortlist[:8],count):
            union=0
            work+=1
            for _,mask in group:
                union|=mask
            if union==full:
                floors.append(sum(v[0] for v,_ in group))
        if len(shortlist)==9:
            floors.append(shortlist[8][0][0]+sum(v[0] for v,_ in shortlist[:count-1]))
    if not small and len(shortlist)>=5:
        floors.append(sum(v[0] for v,_ in shortlist[:5]))
    floor=max(f["fixed_floor"],min(floors))
    if floor<=f["lower"]:
        return realize(bank,width,uses,fee,dict(f,work=work),memo)

    table,costs={},{}
    for (amount,vec,key),_ in shortlist[:8]:
        if amount>=floor:
            continue
        name,m=key.rsplit(":",1)
        table[key]=[codes for g in bank[name][1] for codes in encode_options(g,width,int(m))]
        costs[key]=vec
        work+=sum(len(row) for row in table[key])
    groups=response_sets(table,f["worlds"])
    visited=0

    @lru_cache(None)
    def choose(state,depth):
        nonlocal visited,work
        active={i%width for i in range(f["worlds"]) if state>>i&1}
        if len(active)==1:
            return dict(stage=next(iter(active)),price=0,rounds=0,path=(0,0,0))
        if not depth or visited>=64:
            return None
        visited+=1
        result=None
        for key,masks in groups.items():
            work+=1+len(masks)
            children=sorted({s&state for s in masks if s&state})
            if state in children:
                continue
            branches={}
            for s in children:
                child=choose(s,depth-1)
                if child is None:
                    break
                branches[str(s)]=child
            else:
                worst=max(branches.values(),key=lambda t:(t["price"],t["path"]))
                vector=add(costs[key],worst["path"])
                v=price(vector,STANDARD)
                if v<floor and (result is None or v<result["price"]):
                    result=dict(price=v,path=vector,test=key,branches=branches,
                                rounds=1+max(b["rounds"] for b in branches.values()))
        return result

    tree=choose((1<<f["worlds"])-1,3)
    if active and (not tree or tree["price"]>=incumbent):
        return realize(bank,width,uses,fee,dict(f,work=work,visited=visited),memo)
    f=dict(f,fixed_floor=floor,work=work,visited=visited,shortlist=len(table),
           gap=floor-tree["price"] if tree else 0)
    if tree and route(f,uses,fee)=="feedback":
        plan=dict(status="planned",work=work,tree=tree,price=tree["price"],rounds=tree["rounds"],path=tree["path"])
        return dict(features=dict(f,reason="fallback"),choice="feedback",plan=plan)
    return realize(bank,width,uses,fee,dict(f,reason="fallback_declined"),memo)
