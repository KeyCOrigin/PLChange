"""Optional deeper verification of a small forecast. Never replace a certified plan on a tie."""
from functools import lru_cache
from heapq import nsmallest

from .campaign import response_sets
from .priced import add,price,STANDARD
from .screen import separations
from .strategy import encode_options
from .third import fallback


def improve(bank,width,*,limit=64,depth=4,uses=1,fee=1):
    """Search one representative per pair mask. Only a validated witness can save execution cost."""
    if type(limit)!=int or not 0<=limit<=256 or type(depth)!=int or not 3<=depth<=5:
        raise ValueError("depth or state cap")
    initial=fallback(bank,width,uses,fee,tight=True,refine=True)
    p=initial["plan"]
    f=initial["features"]
    extra=0
    visited=0
    threshold=0

    def keep(why):
        return dict(initial,plan=dict(p,work=p["work"]+extra),lookahead=why,
                    expanded=visited,overhead=extra,threshold=threshold)

    if (not limit or p["status"]!="planned" or len(bank)>8 or f.get("worlds",0)<4
            or "lower" not in f or f["lower"]>=p["price"]):
        return keep("closed")
    # Only try for a cheaper path of at least four steps. The lower bound
    # excludes paths that cannot pay even for four cheapest actions.
    minimum=min(1000+j["times"][-1] for j,_ in bank.values())
    extra+=len(bank)
    threshold=max(f["lower"],4*minimum) if depth>=4 else f["lower"]
    if threshold>=p["price"]:
        return keep("price")
    _,best,work=separations(bank,width,compress=True)
    extra+=work+len(best)
    items=nsmallest(8,(v for m,v in best.items() if m and v[0]<p["price"]))
    table={}
    costs={}
    for _,vec,key in items:
        tag,mask=key.rsplit(":",1)
        table[key]=[x for paths in bank[tag][1] for x in encode_options(paths,width,int(mask))]
        costs[key]=vec
        extra+=sum(map(len,table[key]))
    n=f["worlds"]
    groups=response_sets(table,n)

    @lru_cache(None)
    def best_tree(state,left):
        nonlocal visited,extra
        labels={i%width for i in range(n) if state>>i&1}
        if len(labels)==1:
            return dict(stage=next(iter(labels)),price=0,path=(0,0,0),rounds=0)
        if left==0 or visited>=limit:
            return None
        visited+=1
        winner=None
        for key,states in groups.items():
            extra+=1+len(states)
            children={state&s for s in states if s&state}
            if state in children:
                continue
            branches={}
            for c in sorted(children):
                child=best_tree(c,left-1)
                if child is None:
                    break
                branches[str(c)]=child
            else:
                worst=max(branches.values(),key=lambda v:(v["price"],v["path"]))
                vector=add(costs[key],worst["path"])
                cost=price(vector,STANDARD)
                if cost<(winner["price"] if winner else p["price"]):
                    winner=dict(test=key,branches=branches,path=vector,price=cost,
                                rounds=1+max(b["rounds"] for b in branches.values()))
        return winner

    tree=best_tree((1<<n)-1,depth)
    if not tree:
        return keep("cap" if visited>=limit else "no_gain")
    if 1000*uses*(p["price"]-tree["price"])<=fee*extra:
        return keep("overhead")
    plan=dict(status="planned",tree=tree,work=p["work"]+extra,path=tree["path"],
              price=tree["price"],rounds=tree["rounds"])
    return dict(plan=plan,features=f,choice="feedback",lookahead="better",expanded=visited,
                overhead=extra,threshold=threshold)
