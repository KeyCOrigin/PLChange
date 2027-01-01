"""Retrospective oracle and cost accounting. No oracle inputs permitted by the router."""
from collections import Counter

from ..core.data import ROOT
from ..verification.priced import total
from ..verification.routing import solve,verify,execute
from ..verification.screen import inspect,route
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import BASE as OLD,banks,allowed

BASE=ROOT/"evidence/144-oracle"


def validate(r,p,screen=inspect):
    bank=allowed(r)
    w=r["width"]
    run=execute(bank,w,screen=screen)
    f=run["features"]
    if p["features"]!=f or run["choice"]!=p["choice"]:
        raise ValueError("Decision drift")
    ref=solve(bank,w,["fixed","feedback"])
    verify(bank,w,{**ref,"selected":run["plan"]})
    a,b=ref["fixed"],ref["feedback"]
    status=a["status"]
    if (status!=b["status"] or status!=run["plan"]["status"] or
        run["plan"].get("price")!=ref[run["choice"]].get("price") or
        status=="planned" and b["price"]>a["price"]):
        raise ValueError("Inconsistent route")
    if f["reason"]=="blocked" and status!="unresolved":
        raise ValueError("Bad conflict")
    if status=="planned" and "lower" in f and f["lower"]>b["price"]:
        raise ValueError("Invalid lower bound")
    if "upper" in f and f["upper"]<a["price"]:
        raise ValueError("Invalid upper bound")
    return dict(**p,plans=ref,selected=run["plan"],direct=run["direct"],status=status)


def bill(r,uses=1,fee=1):
    a,b=r["plans"]["fixed"],r["plans"]["feedback"]
    f=r["features"]
    values={k:total(p,uses,fee) for k,p in r["plans"].items()}
    values.update(both=1000*uses*min(a["price"],b["price"])+fee*(a["work"]+b["work"]-a["reduction"]),
                  oracle=min(values.values()))
    choices={"screen":route(f,uses,fee),"size":"feedback" if f["worlds"]>2 else "fixed"}
    choices.update({k:route(v,uses,fee) for k,v in r["controls"].items()})
    for method,choice in choices.items():
        cost=0 if method=="size" else r["controls"].get(method,f)["work"]
        values[method]=values[choice]+cost*fee
    values["dispatch"]=1000*uses*f["value"]+fee*f["work"] if r["direct"] else values["screen"]
    return dict(id=r["id"],gold="feedback" if values["feedback"]<values["fixed"] else "fixed",
                choices=choices,costs=values)


def metrics(rows,uses=1,fee=1):
    paid=[bill(r,uses,fee) for r in rows if r["status"]=="planned"]
    status=dict(Counter(r["status"] for r in rows))
    unpriced=sum(r["selected"]["work"] for r in rows if r["status"]!="planned")
    if not paid:
        return dict(status=status,unpriced_work=unpriced)
    methods={}
    for method in paid[0]["choices"]:
        c=Counter((s["gold"]=="feedback",s["choices"][method]=="feedback") for s in paid)
        methods[method]=dict(tp=c[True,True],fp=c[False,True],fn=c[True,False],tn=c[False,False])
    totals={m:sum(s["costs"][m] for s in paid) for m in paid[0]["costs"]}
    delta={m:v-totals["fixed"] for m,v in totals.items()}
    return dict(status=status,unpriced_work=unpriced,confusion=methods,totals=totals,vs_fixed=delta,
                direct=sum(bool(r["direct"]) for r in rows))


def assess(out,folder,screen=inspect):
    check_native(folder/"result")
    preds=read_rows(folder/"result/predictions.jsonl.gz")
    rows=[]
    for r,p in zip(banks(folder/"bank"),preds,strict=True):
        if r["id"]!=p["id"]:
            raise ValueError("Identity mismatch")
        rows.append(validate(r,p,screen))
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",[r for r in rows if r["status"]!="planned" or r["choice"]!=bill(r)["gold"]])
    details={g:metrics(rs) for g,rs in grouped(rows,lambda r:r["group"]).items()}
    jsonl(out/"metrics.jsonl",[dict(group=g,**s) for g,s in details.items()])
    return {g:dict(status=s["status"],screen=s.get("confusion",{}).get("screen"),
                   vs_fixed=s.get("vs_fixed",{}),direct=s.get("direct")) for g,s in details.items()}


if __name__=="__main__":
    command(lambda out:assess(out,OLD),__doc__)
