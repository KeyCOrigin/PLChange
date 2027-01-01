"""Reuse separation masks for exact fixed planning. Only route promising cases to tree search."""
from functools import lru_cache
from itertools import product

from .preview import preview
from .screen import pack,route,separations
from .priced import add,masks
from .routing import solve


def conflict(bank,width,pair):
    """One full-channel common noisy response per test projects to every cheaper sensor."""
    result={}
    work=0
    for tag,(_,groups) in bank.items():
        options=[]
        for w in pair:
            h,index=divmod(w,width)
            values={pack(line[index+1][8:],width) for line in groups[h]}
            options.append(sorted(values))
            work+=len(groups[h])
        for a,b in product(*options):
            work+=1
            delta=a^b
            if delta.bit_count()<=2:
                # For two differing bits, change the lowest bit in a towards b.
                center=a^(delta&-delta) if delta.bit_count()==2 else a
                break
        else:
            raise ValueError("Missing common report")
        sink=center>>(8*(width-1))
        for mask in masks(width):
            code=int(f"{sink:08b}"[::-1],2)
            fields=mask
            while fields:
                bit=fields&-fields
                code=(code<<1)|int(bool(center&bit))
                fields^=bit
            work+=1+mask.bit_count()
            result[f"{tag}:{mask}"]=code
    return dict(status="unresolved",work=work,pair=list(pair),common=result)


def cover(bank,width,pairs,best):
    work=0
    options=[]
    for i,pair in enumerate(pairs):
        work+=len(best)
        choices=[mask for mask in best if mask>>i&1]
        if not choices:
            r=conflict(bank,width,pair)
            r["work"]+=work
            return r
        options.append(choices)
    priority=sorted(range(len(pairs)),key=lambda i:len(options[i]))

    @lru_cache(None)
    def visit(todo):
        nonlocal work
        if not todo:
            return 0,(0,0,0),()
        first=next(i for i in priority if todo>>i&1)
        result=None
        for covered in options[first]:
            work+=1
            price,vec,key=best[covered]
            rest,path,keys=visit(todo&~covered)
            value=(price+rest,add(vec,path),(key,*keys))
            if result is None or value<result:
                result=value
        return result
    price,vec,keys=visit((1<<len(pairs))-1)
    return dict(status="planned",work=work,price=price,path=vec,fixed=list(keys),rounds=len(keys),
                states=visit.cache_info().currsize)


def fixed(bank,width):
    """No preview in this matched baseline. Only the coverage graph is needed."""
    if not bank:
        return dict(status="empty",work=0)
    pairs,best,work=separations(bank,width,compress=True)
    p=cover(bank,width,pairs,best)
    p["work"]+=work
    return p


def select(bank,width,uses=1,fee=1):
    memo={}
    f=preview(bank,width,details=memo)
    chosen=route(f,uses,fee)
    reason=f["reason"]
    if reason=="empty":
        p=dict(status="empty",work=0)
    elif reason=="single":
        p=dict(status="planned",work=0,path=f["vector"],rounds=1,price=f["value"],fixed=[f["key"]])
    elif reason=="blocked":
        p=conflict(bank,width,f["pair"])
    elif chosen=="feedback":
        p=solve(bank,width,[chosen])[chosen]
    else:
        p=cover(bank,width,memo["pairs"],memo["best"])
    p["work"]+=f["work"]
    return dict(features=f,choice=chosen,plan=p)
