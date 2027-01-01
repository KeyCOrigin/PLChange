"""How much adaptive value survives a trusted phase observation? Matched permissions and billing."""
from ..core.data import ROOT
from ..verification.routing import verify,solve
from .exp97 import check_native
from .common import command,jsonl,read_rows,grouped
from . import exp186,exp193

BASE=ROOT/"evidence/199-reveal"


def run(out):
    rows=[]
    evidence=[]
    for batch,folder,tasks in (("old",exp186.BASE,exp186.tasks()),("fresh",exp193.BASE,exp193.panels())):
        check_native(folder/"result")
        refs=read_rows(folder/"result"/("plans.jsonl.gz" if batch=="old" else "proofs.jsonl.gz"))
        for (meta,b),t in zip(tasks,refs,strict=True):
            if meta["phase"]!="stable":
                continue
            if any(v!=t[k] for k,v in meta.items()):
                raise ValueError("mismatched scenario")
            f,a=t["plans"]["fixed"],t["plans"]["feedback"]
            known=[]
            for index in (0,1):
                bank={tag:[j,[g[index]]] for tag,(j,g) in b.items()}
                plans=solve(bank,4,["fixed","feedback"])
                verify(bank,4,plans)
                known.append(plans)
            row=dict(batch=batch,**meta,hidden=a["status"],
                     visible=all(p["fixed"]["status"]=="planned" for p in known))
            if row["visible"]:
                low=max(p["fixed"]["price"] for p in known)
                adapt=max(p["feedback"]["price"] for p in known)
                row.update(fixed_known=low,active_known=adapt,remaining=low-adapt)
            if a["status"]=="planned":
                if not row["visible"] or row["fixed_known"]>f["price"] or row["active_known"]>a["price"]:
                    raise ValueError("revealing the phase must not hurt at equal cost")
                row.update(fixed=f["price"],active=a["price"],gain=f["price"]-a["price"],
                           break_even=a["price"]-row["fixed_known"],trusted_better=low+20<a["price"])
            rows.append(row)
            evidence.append(dict(meta,batch=batch,known=known))
    jsonl(out/"revealed.jsonl",rows)
    jsonl(out/"proofs.jsonl.gz",evidence)
    jsonl(out/"failures.jsonl",(r for r in rows if not r["visible"] or r.get("remaining")))
    def metrics(v):
        ok=[r for r in v if "gain" in r]
        return dict(n=len(v),solved=len(ok),revealed=sum(r["visible"] for r in v),
                    hidden_gain=sum(r["gain"]>0 for r in ok),after_gain=sum(r["remaining"]>0 for r in ok),
                    persistent=sum(r["gain"]>0 and r["remaining"]>0 for r in ok),
                    better_by_one_bit=sum(r["trusted_better"] for r in ok),
                    better_by_one_full_trial=sum(r["break_even"]>1000 for r in ok))
    return {k:metrics(v) for k,v in grouped(rows,lambda s:s["batch"]).items()}


if __name__=="__main__":
    command(run,__doc__)
