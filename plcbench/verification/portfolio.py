"""Certified least worst-case cost among finite fixed, feedback and phase-first policies."""
from .priced import catalogue,reduce_actions,plan,audit,price,STANDARD


def split(bank):
    if not bank or any(len(g)!=2 for _,g in bank.values()):
        raise ValueError("two persistent phases required")
    return [{k:[job,[g[i]]] for k,(job,g) in bank.items()} for i in (0,1)]


def branch(bank,width,*,prune=True):
    """If any adaptive improvement must cost >= two actions, cheap fixed is final."""
    phases={len(g) for j,g in bank.values()}
    if len(phases)!=1 or not phases<={1,2}:
        raise ValueError("inconsistent phases")
    y=list(range(width))*phases.pop()
    table,costs=catalogue(bank,width)
    t,c,work=reduce_actions(y,table,costs)
    fixed=plan(y,t,c,False)
    work+=fixed["work"]
    def check(row):
        if row["status"]=="unresolved":
            a,b=row["pair"]
            row["common"]={k:min(v[a]&v[b]) for k,v in table.items()}
        row["checked"]=audit(y,table,costs,row)
        return row
    result={"fixed":check(fixed)}
    reason="searched"
    lower=min(price(x,STANDARD) for x in costs.values())
    if prune and fixed["status"]=="unresolved":
        reason="collision"
    elif prune and fixed["price"]<=2*lower:
        reason="two_action_bound"
    else:
        a=check(plan(y,t,c,True))
        work+=a["work"]
        if (a["status"]!=fixed["status"] or
                a["status"]=="planned" and a["price"]>fixed["price"]):
            raise ValueError("inconsistent frontier")
        result["feedback"]=a
    return dict(plans=result,reason=reason,work=work,lower=lower)


def offers(proof):
    no=proof["hidden"]["plans"]
    if no["fixed"]["status"]=="planned":
        for k in ("fixed","feedback"):
            if k not in no:
                continue
            p=no[k]
            yield dict(method=k,execution=p["price"],rounds=p["rounds"],path=p["path"],branches=[k])
    if "seen" in proof and all(b["plans"]["fixed"]["status"]=="planned" for b in proof["seen"]):
        for active in (False,True):
            keys=["feedback" if active and "feedback" in b["plans"] and
                  b["plans"]["feedback"]["price"]<b["plans"]["fixed"]["price"] else "fixed"
                  for b in proof["seen"]]
            selected=[b["plans"][k] for b,k in zip(proof["seen"],keys,strict=True)]
            worst=max(selected,key=lambda p:(p["price"],tuple(p["path"])))
            if not active or "feedback" in keys:
                yield dict(method="observe",execution=worst["price"],rounds=max(t["rounds"] for t in selected),
                           path=worst["path"],branches=keys)


def decide(proof,fee=20,*,quality="trusted",uses=1,rate=1):
    """One-off setup for each diagnosis. Work is paid once for all branches searched."""
    copies={"trusted":1,"one_flip":3,"unverified":0}[quality]
    if min(fee,rate)<0 or uses<1:
        raise ValueError("negative tariff")
    if fee*copies<proof.get("min_fee",0) and copies:
        raise ValueError("pruned at a higher tariff")
    options=[]
    for v in offers(proof):
        measure=v["method"]=="observe"
        if measure and not copies:
            continue
        extra=copies if measure else 0
        cost=v["execution"]+extra*fee
        options.append(dict(v,copies=extra,price=cost))
    work=sum(s["work"] for s in [proof["hidden"],*proof.get("seen",[])])
    if not options:
        return dict(status="unresolved",work=work,planning=work*rate)
    winner=min(options,key=lambda v:v["price"])
    return dict(winner,status="planned",work=work,planning=rate*work,
                total_milli=winner["price"]*1000*uses+rate*work)


def optimize(bank,width,fee=20,*,quality="trusted",prune=True,uses=1,rate=1):
    proof=dict(hidden=branch(bank,width,prune=prune))
    first=decide(proof,fee,quality=quality)
    if len(next(iter(bank.values()))[1])==2 and quality!="unverified":
        threshold=fee*(3 if quality=="one_flip" else 1)
        if prune and first["status"]=="planned" and proof["hidden"]["lower"]+threshold>=first["price"]:
            proof["min_fee"]=threshold
        else:
            proof["seen"]=[branch(b,width,prune=prune) for b in split(bank)]
    return decide(proof,fee,quality=quality,uses=uses,rate=rate),proof
