"""Exact portfolio with per-request reuse of observations. No mutable cross-project cache."""
from .verification.priced import plan,price,STANDARD,audit,masks,catalogue,reduce_actions
from .verification.portfolio import decide,split
from .verification.strategy import encode_options
from .verification.campaign import response_sets


def prepared(bank,width):
    """Cache identical waveform tuples, then reuse their report sets for known-phase subproblems."""
    if width not in (2,3,4) or not bank:
        raise ValueError("invalid diagnostic family")
    table={}
    costs={}
    cache={}
    for tag,(job,groups) in bank.items():
        for mask in masks(width):
            key=f"{tag}:{mask}"
            fields=[]
            for traces in groups:
                state=mask,tuple(tuple(row[1:]) for row in traces)
                if state not in cache:
                    cache[state]=encode_options(traces,width,mask)
                fields.extend(cache[state])
            table[key]=fields
            costs[key]=(1,mask.bit_count(),job["times"][-1])
    return table,costs


def compress(y,table,costs):
    """Outcome equivalence as in reduce_actions, with local memoization for repeated signals."""
    cache={}
    best={}
    work=0
    for k,row in table.items():
        sig=tuple(map(id,row))
        if sig not in cache:
            cache[sig]=tuple(response_sets({k:row},len(y))[k])
        groups=cache[sig]
        work+=sum(len(v) for v in row)+1+len(groups)
        item=price(costs[k],STANDARD),costs[k],k
        if groups not in best or item<best[groups]:
            best[groups]=item
    kept=sorted(r[-1] for r in best.values())
    return {k:table[k] for k in kept},{k:costs[k] for k in kept},work


def solve_table(y,table,costs,cached):
    t,c,work=(compress if cached else reduce_actions)(y,table,costs)
    fixed=plan(y,t,c,False)
    plans={"fixed":fixed}
    if fixed["status"]=="unresolved":
        a,b=fixed["pair"]
        fixed["common"]={k:min(v[a]&v[b]) for k,v in table.items()}
    elif fixed["price"]>2*min(price(v,STANDARD) for v in costs.values()):
        plans["feedback"]=plan(y,t,c,True)
    for p in plans.values():
        p["checked"]=audit(y,table,costs,p)
        work+=p["work"]
    return dict(plans=plans,work=work)


def choose(bank,width,fee=20,*,quality="trusted",cached=True,reuse=True,rate=1,uses=1):
    """Solve once for hidden phase and each observable phase, verify on original supports."""
    if not bank or width not in (2,3,4) or {len(v) for _,v in bank.values()} not in ({1},{2}):
        raise ValueError("unsupported bank")
    build=prepared if cached else catalogue
    table,costs=build(bank,width)
    y=list(range(width))
    n=len(next(iter(bank.values()))[1])
    proof=dict(hidden=solve_table(y*n,table,costs,cached))
    if n==2 and quality!="unverified":
        proof["seen"]=[]
        for i,b in enumerate(split(bank)):
            part={k:v[i*width:(i+1)*width] for k,v in table.items()} if reuse else build(b,width)[0]
            proof["seen"].append(solve_table(y,part,costs,cached))
    return decide(proof,fee,quality=quality,rate=rate,uses=uses),proof
