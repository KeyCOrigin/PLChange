"""Paired exact audit of previously sealed stress predictions with raw report checks."""
from ..core.data import ROOT
from ..verification.preview import preview
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from .exp144 import bill,metrics,validate
from .exp156 import BASE as SOURCE,tasks

BASE=ROOT/"evidence/157-stress"


def run(out):
    check_native(SOURCE/"result")
    preds=read_rows(SOURCE/"result/predictions.jsonl.gz")
    records=[]
    errors=[]
    arms=[]
    for r,p in zip(tasks(),preds,strict=True):
        if r["id"]!=p["id"]:
            raise ValueError("Stale inputs")
        row=validate(r,p,preview)
        records.append(row)
        a,b=row["plans"]["fixed"],row["plans"]["feedback"]
        arm=dict(id=r["id"],status=row["status"],tests=len(r["allowed"]),choice=p["choice"],
                 cost=[a.get("price"),b.get("price")],path=[a.get("path"),b.get("path")])
        if row["status"]=="planned":
            result=bill(row)
            gain=a["price"]-b["price"] if p["choice"]=="feedback" else 0
            incremental=p["features"]["work"]+row["plans"][p["choice"]]["work"]-a["work"]
            first=max(1,incremental//(1000*gain)+1) if gain else None
            arm.update(gold=result["gold"],first=first,additional_work=incremental,
                       saving=result["costs"]["fixed"]-result["costs"]["dispatch"])
            if p["choice"]!=result["gold"] or arm["saving"]<0:
                errors.append(arm)
        else:
            errors.append(arm)
        arms.append(arm)
    jsonl(out/"policies.jsonl.gz",records)
    jsonl(out/"failures.jsonl.gz",errors)
    jsonl(out/"arms.jsonl",arms)
    groups=grouped(records,lambda r:r["group"])
    jsonl(out/"sensitivity.jsonl.gz",[dict(group=k,uses=n,rate=f,**metrics(v,n,f))
         for k,v in groups.items() for n in (1,2,5,10,100) for f in (0,1,10,100,1000)])
    summary={}
    for k,v in groups.items():
        s=metrics(v)
        summary[k]=dict(status=s["status"],confusion=s["confusion"]["screen"],
                        vs_fixed=s["vs_fixed"]["dispatch"],work_unpriced=s["unpriced_work"])
    return summary


if __name__=="__main__":
    command(run,__doc__)
