"""One-branch dispatch for production, independent full-table replay for offline validation."""
from .priced import audit,catalogue,plan,reduce_actions
from .screen import inspect,route


def solve(bank,width,methods):
    """Call only requested solver(s). Charge common reduction once per alternative."""
    if not bank:
        return {m:dict(status="empty",work=0) for m in methods}
    y=list(range(width))*len(next(iter(bank.values()))[1])
    table,costs=catalogue(bank,width)
    t,c,work=reduce_actions(y,table,costs)
    result={}
    for method in methods:
        if method not in ("feedback","fixed"):
            raise ValueError("Unknown solver")
        row=plan(y,t,c,method=="feedback")
        if row["status"]=="unresolved":
            a,b=row["pair"]
            row["common"]={k:min(s[a]&s[b]) for k,s in table.items()}
        row.update(work=row["work"]+work,reduction=work,actions=len(table),distinct=len(t))
        result[method]=row
    return result


def execute(bank,width,uses=1,fee=1,screen=inspect):
    features=screen(bank,width)
    choice=route(features,uses,fee)
    direct=features.get("complete") and features["reason"]=="single"
    if direct:
        p=dict(status="planned",work=0,path=features["vector"],rounds=1,
               price=features["value"],fixed=[features["key"]])
    else:
        p=solve(bank,width,[choice])[choice]
    return dict(features=features,choice=choice,direct=bool(direct),
                plan=dict(p,work=p["work"]+features["work"]))


def verify(bank,width,plans):
    if not bank:
        if any(p["status"]!="empty" for p in plans.values()):
            raise ValueError("Planned with no permissions")
        return
    y=list(range(width))*len(next(iter(bank.values()))[1])
    table,costs=catalogue(bank,width)
    for p in plans.values():
        p["checked"]=audit(y,table,costs,p)
