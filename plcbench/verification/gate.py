"""Use pre-solve lower bounds to omit search without sacrificing worst-case execution cost."""
from .compact import cover
from .screen import inspect
from .routing import solve,verify
from .portfolio import decide,split


def start(bank,width):
    info={}
    f=inspect(bank,width,details=info,compress=True)
    p=cover(bank,width,info["pairs"],info["best"])
    lower=f.get("lower",p.get("price"))
    return dict(reason=f["reason"],lower=lower,plans={"fixed":p},work=f["work"]+p["work"])


def select(bank,width,fee=20,*,quality="trusted",rate=1,uses=1):
    """Price a stable side channel and only expand feedback trees that might improve the incumbent."""
    if not bank or width not in (2,3,4) or len(next(iter(bank.values()))[1]) not in (1,2):
        raise ValueError("unsupported bank")
    copies={"trusted":1,"one_flip":3,"unverified":0}[quality]
    hidden=start(bank,width)
    proof={"hidden":hidden}
    sources=[(hidden,bank)]
    if copies and len(next(iter(bank.values()))[1])==2:
        parts=split(bank)
        proof["seen"]=[start(b,width) for b in parts]
        sources.extend(zip(proof["seen"],parts))

    def improve(node,b):
        a=solve(b,width,["feedback"])["feedback"]
        node["plans"]["feedback"]=a
        node["work"]+=a["work"]

    visible=sources[1:]
    price=hidden["plans"]["fixed"].get("price")
    bound=None
    if visible and all(t["lower"] is not None for t,_ in visible):
        # Try to cheapen the worse phase first. No branch can beat the other's lower bound.
        bound=max(t["lower"] for t,b in visible)+copies*fee
        if price is None or bound<price:
            for t,b in sorted(visible,key=lambda s:-s[0]["plans"]["fixed"]["price"]):
                limit=max(t["lower"],max(min(v["price"] for v in s["plans"].values())
                            if "feedback" in s["plans"] else s["lower"] for s,_ in visible))
                if price is not None and limit+copies*fee>=price:
                    break
                if t["plans"]["fixed"]["price"]>limit:
                    improve(t,b)
    current=decide(proof,fee,quality=quality)
    if price is not None and hidden["lower"]<price and hidden["lower"]<=current["price"]:
        improve(hidden,bank)
    result=decide(proof,fee,quality=quality,rate=rate,uses=uses)
    for node,b in sources:
        verify(b,width,node["plans"])
    return dict(result,expanded=sum("feedback" in s["plans"] for s,_ in sources),
                branches_checked=len(sources)),proof
