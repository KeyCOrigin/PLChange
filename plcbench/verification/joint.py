"""Exact joint report supports for one-bit errors. Input coordinates may be sparse."""
from .priced import masks,plan,price,STANDARD
from .screen import pack
from .compact import fixed


def supports(centers,fields):
    """Group by identical clean word. Only neighbors within two flips can share a report."""
    combined={}
    for j,words in enumerate(centers):
        for word in words:
            x=word&fields
            combined[x]=combined.get(x,0)|(1<<j)
    result=set()
    work=len(combined)**2
    for x,worlds in combined.items():
        clean=worlds
        flips={}
        for y,other in combined.items():
            change=x^y
            weight=change.bit_count()
            if weight==1:
                clean|=other
            if weight in (1,2):
                while change:
                    bit=change&-change
                    flips[bit]=flips.get(bit,worlds)|other
                    change^=bit
                    work+=1
        result.add(clean)
        result.update(flips.values())
        if fields.bit_count()>len(flips):
            result.add(worlds)
    return tuple(sorted(result)),work


def compressed(bank,width):
    reps={}
    seen=set()
    work=0
    for key,(j,groups) in sorted(bank.items(),key=lambda p:(p[1][0]["times"][-1],p[0])):
        centers=tuple(frozenset(pack(v[i+1][8:],width) for v in g) for g in groups for i in range(width))
        work+=sum(len(g) for g in groups)*width
        if centers in seen:
            continue
        seen.add(centers)
        for mask in masks(width):
            signature,units=supports(centers,(255<<(8*(width-1)))|mask)
            work+=units+len(signature)
            vec=(1,mask.bit_count(),j["times"][-1])
            item=price(vec,STANDARD),vec,f"{key}:{mask}"
            if signature not in reps or item<reps[signature]:
                reps[signature]=item
    table={}
    costs={}
    for sig,(_,vec,key) in reps.items():
        table[key]=[{s for s in sig if s>>i&1} for i in range(len(centers))]
        costs[key]=vec
    return table,costs,work


def joint(bank,width,uses=1,fee=1):
    """Optional exact solver when multiple clocks can produce a different joint report per trial."""
    baseline=fixed(bank,width)
    if baseline["status"]!="planned":
        return dict(mode="blocked",plan=baseline)
    cheapest=min(1000+j["times"][-1] for j,_ in bank.values())
    work=baseline["work"]+len(bank)
    if width==2 and len(next(iter(bank.values()))[1])==1 or baseline["price"]<=2*cheapest:
        return dict(mode="single",plan=dict(baseline,work=work))
    table,costs,count=compressed(bank,width)
    labels=list(range(width))*len(next(iter(bank.values()))[1])
    tree=plan(labels,table,costs,True)
    work+=count+tree["work"]
    if tree["status"]!="planned" or tree["price"]>baseline["price"]:
        raise ValueError("inconsistent joint reduction")
    if 1000*uses*(baseline["price"]-tree["price"])>fee*(work-baseline["work"]):
        return dict(mode="feedback",plan=dict(tree,work=work))
    return dict(mode="fixed",plan=dict(baseline,work=work))
