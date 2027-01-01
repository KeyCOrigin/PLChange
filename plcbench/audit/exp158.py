"""Compare to matched compact fixed solves, charging all branches and verifying every report."""
from ..core.data import ROOT
from ..verification.compact import fixed,select
from ..verification.routing import verify
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import banks,allowed
from .exp144 import BASE as OLD
from .exp145 import BASE as PREVIEW
from .exp156 import tasks
from .exp157 import BASE as STRESS

BASE=ROOT/"evidence/158-reuse"


def dataset():
    check_native(PREVIEW/"prediction")
    chosen=read_rows(PREVIEW/"prediction/predictions.jsonl.gz")
    for source,inputs in ((OLD,banks()),(STRESS,tasks())):
        check_native(source/"result")
        refs=read_rows(source/"result/policies.jsonl.gz")
        for i,(r,t) in enumerate(zip(inputs,refs,strict=True)):
            p=chosen[i] if source==OLD else t
            if p["id"]!=r["id"] or r["id"]!=t["id"]:
                raise ValueError("Input drift")
            yield r,p,t["plans"]


def aggregate(rows):
    ok=[r for r in rows if r["status"]=="planned"]
    bad=[r for r in rows if r["status"]!="planned"]
    delta=sum(r["delta"] for r in ok)
    saving=sum(r["gain"] for r in ok)
    extra=sum(r["extra"] for r in ok)
    return dict(planned=len(ok),other=len(bad),calls=sum(r["choice"]=="feedback" for r in ok),
                vs_compact=delta,vs_original=sum(r["vs_original"] for r in ok),extra=extra,
                gain=saving,first_use=max(1,extra//(1000*saving)+1) if saving else None,
                other_work={k:sum(r["work"][k] for r in bad) for k in ("compact","selected","original")})


def run(out):
    rows=[]
    plans=[]
    for r,p,refs in dataset():
        bank=allowed(r)
        width=r["width"]
        chosen=select(bank,width)
        static=fixed(bank,width)
        choice=chosen["choice"]
        selected=chosen["plan"]
        if choice!=p["choice"] or p["features"]!=chosen["features"]:
            raise ValueError("Changed decision")
        verify(bank,width,dict(compact=static,selected=selected))
        for name,v in (("fixed",static),(choice,selected)):
            if v["status"]!=refs[name]["status"] or v.get("price")!=refs[name].get("price"):
                raise ValueError("Policy quality changed")
        original=refs["fixed"]
        row=dict(group=r["group"],id=r["id"],width=width,status=selected["status"],choice=choice,
                 reason=p["features"]["reason"],actions=len(bank),
                 work=dict(compact=static["work"],selected=selected["work"],original=original["work"]))
        if selected["status"]=="planned":
            row.update(gain=static["price"]-selected["price"],extra=selected["work"]-static["work"],
                       delta=total(selected)-total(static),vs_original=total(selected)-total(original))
        rows.append(row)
        plans.append(dict(id=r["id"],selected=selected,compact=static))
    jsonl(out/"bills.jsonl",rows)
    jsonl(out/"proofs.jsonl.gz",plans)
    jsonl(out/"losses.jsonl.gz",[r for r in rows if r["status"]!="planned" or r["delta"]>0])
    return {g:aggregate(group) for g,group in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    command(run,__doc__)
