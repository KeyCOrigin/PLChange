"""Score policy witnesses without full tree search. Compare to matched compact fixed execution."""
from ..core.data import ROOT
from ..verification.bounded import recommend
from ..verification.priced import total
from ..verification.routing import verify
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from .exp143 import allowed
from .exp158 import BASE as PRIOR,dataset,aggregate

BASE=ROOT/"evidence/159-witness"


def run(out):
    check_native(PRIOR/"result")
    proved=read_rows(PRIOR/"result/proofs.jsonl.gz")
    rows=[]
    chosen=[]
    failures=[]
    for (r,p,refs),proof in zip(dataset(),proved,strict=True):
        bank=allowed(r)
        width=r["width"]
        dispatch=recommend(bank,width)
        plan=dispatch["plan"]
        if r["id"]!=proof["id"] or dispatch["choice"]!=p["choice"] or dispatch["features"]!=p["features"]:
            raise ValueError("Preview drift")
        verify(bank,width,dict(chosen=plan))
        static,expensive=proof["compact"],proof["selected"]
        if static["status"]!=plan["status"]:
            raise ValueError("Status mismatch")
        row=dict(id=r["id"],group=r["group"],choice=p["choice"],status=plan["status"],
                 work=dict(compact=static["work"],selected=plan["work"],original=refs["fixed"]["work"],
                           tree=expensive["work"]),checked=plan["checked"] if bank else 0)
        if plan["status"]=="planned":
            row.update(delta=total(plan)-total(static),vs_original=total(plan)-total(refs["fixed"]),
                       extra=plan["work"]-static["work"],gain=static["price"]-plan["price"],
                       path_gap=plan["price"]-refs["feedback"]["price"])
            if row["path_gap"]<0:
                raise ValueError("Beat exhaustive oracle")
        if row.get("path_gap") or row.get("delta",0)>0 or row["status"]!="planned":
            failures.append(row)
        if "tree" in plan:
            chosen.append(dict(id=r["id"],plan=plan))
        rows.append(row)
    for key,items in (("bills",rows),("losses",failures),("trees",chosen)):
        jsonl(out/(key+".jsonl.gz"),items)
    stats={}
    for k,v in grouped(rows,lambda r:r["group"]).items():
        s=aggregate(v)
        stats[k]=dict(n=len(v),planned=s["planned"],calls=s["calls"],delta=s["vs_compact"],first=s["first_use"],
                      path_miss=sum(bool(r.get("path_gap")) for r in v),checked=sum(r["checked"] for r in v))
    return stats


if __name__=="__main__":
    command(run,__doc__)
