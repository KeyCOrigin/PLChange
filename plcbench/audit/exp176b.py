"""Paired regression. A report may select one sensor mode per trial, no free extra bits."""
from itertools import combinations
from ..verification.screen import pack
from ..verification.routing import solve,verify
from ..verification.third import fallback
from .common import command,jsonl,grouped
from .exp143 import banks,allowed
from . import exp175


def joint(r,s):
    end,event=allowed(r),allowed(s)
    if (r["case"]!=s["case"] or (r["view"],s["view"])!=("end","event")
            or end.keys()!=event.keys()):
        raise ValueError("unpaired case")
    hold={}
    for k,(j,g) in end.items():
        j2,h=event[k]
        if j!=j2:
            raise ValueError("unpaired clocks")
        rows=[]
        for a,b in zip(g[0],h[0],strict=True):
            rows.append(["".join(format(int(x,16)|int(y,16),"x") for x,y in zip(p,q,strict=True))
                         for p,q in zip(a,b,strict=True)])
        hold[k]=j,[rows]
    choice={"q"+k:v for k,v in end.items()}|{"e"+k:v for k,v in event.items()}
    return dict(end=end,event=event,union=hold,choice=choice,menu=choice|{"u"+k:v for k,v in hold.items()})


def distances(bank,w):
    """Maximum robust Hamming distance per reset pair when every bit is affordable."""
    result=[]
    for a,b in combinations(range(w),2):
        values=[]
        for key,(_,g) in bank.items():
            rows=g[0]
            left,right=({pack(x[j+1][8:],w) for x in rows} for j in (a,b))
            worst=min((x^y).bit_count() for x in left for y in right)
            nominal=(pack(rows[0][a+1][8:],w)^pack(rows[0][b+1][8:],w)).bit_count()
            values.append((worst,nominal,key))
        d,_,k=max(values)
        result.append(dict(pair=[a,b],robust=d,tag=k,nominal=max(r[1] for r in values)))
    return result


def audit(out,base):
    rows=[]
    proofs=[]
    inputs=banks(base/"bank")
    for r,s in zip(inputs[::2],inputs[1::2],strict=True):
        w=r["width"]
        for name,b in joint(r,s).items():
            pred=fallback(b,w)
            plans=solve(b,w,["fixed","feedback"])
            plans["selected"]=pred["plan"]
            verify(b,w,plans)
            f,a,d=plans.values()
            pairs=distances(b,w)
            worst=min(p["robust"] for p in pairs)
            if (worst>2)!=(f["status"]=="planned") or f["status"]!=d["status"]:
                raise ValueError("distance and planner disagree")
            row=dict(case=r["case"],repo=r["repo"],unit=r["unit"],mode=name,group=r["group"].split(".")[0],
                     worst=worst,nominal=min(p["nominal"] for p in pairs),pairs=pairs,choice=pred["choice"],
                     prices=[p.get("price") for p in plans.values()],status=f["status"],rounds=f.get("rounds"))
            rows.append(row)
            proofs.append(dict(case=r["case"],mode=name,plans=plans))
    jsonl(out/"contrast.jsonl",rows)
    jsonl(out/"proofs.jsonl.gz",proofs)
    jsonl(out/"failures.jsonl",(r for r in rows if r["worst"]<=2 or r["prices"][1]!=r["prices"][2]))
    return {k:dict(n=len(v),budget0=sum(t["worst"]>0 for t in v),budget1=sum(t["worst"]>2 for t in v),
                   budget2=sum(t["worst"]>4 for t in v),nominal1=sum(t["nominal"]>2 for t in v),
                   gains=sum(t["prices"][0]!=t["prices"][1] for t in v))
            for k,v in grouped(rows,lambda r:r["group"]+"."+r["mode"]).items()}


if __name__=="__main__":
    command(lambda out:audit(out,exp175.BASE),__doc__)
