"""Full fixed/tree replays and order-sensitive local predictions, retaining common transcripts."""
from collections import Counter
from ..core.data import ROOT
from ..verification.routing import solve,verify
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import allowed,banks
from . import exp175

BASE=ROOT/"evidence/176-replay"


def summary(rows):
    ok=[s for s in rows if s["status"]=="planned"]
    return dict(n=len(rows),programs=len({s["key"] for s in rows}),solved=len(ok),
                single=sum(s["rounds"]==1 for s in ok),gain=sum(s["gain"]>0 for s in ok),
                total_gain=sum(s["label"] for s in ok),calls=sum(s["choice"]=="feedback" for s in rows),
                missed=sum(s["regret"]>0 for s in ok),extra_work=sum(s["extra_work"] for s in rows))


def replay(out,base):
    check_native(base/"result")
    check_native(base/"frozen")
    predictions=read_rows(base/"result/predictions.jsonl.gz")
    rows=[]
    proofs=[]
    for r,p in zip(banks(base/"bank"),predictions,strict=True):
        if r["id"]!=p["id"]:
            raise ValueError("changed inputs")
        b=allowed(r)
        w=r["width"]
        plans=solve(b,w,["fixed","feedback"])
        f,a=plans.values()
        c,d=p["compact"],p["plan"]
        plans.update(compact=c,selected=d)
        verify(b,w,plans)
        if len({v["status"] for v in plans.values()})!=1:
            raise ValueError("feasibility disagreement")
        s={k:r[k] for k in ("id","key","group","case","repo","unit","width","view")}
        s.update(status=d["status"],choice=p["choice"],reason=p["features"]["reason"],
                 extra_work=d["work"]-c["work"],actions=len(b))
        if f["status"]=="planned":
            if f["price"]!=c["price"] or a["price"]>min(c["price"],d["price"]):
                raise ValueError("optimality disagreement")
            s.update(gain=f["price"]-a["price"],rounds=c["rounds"],regret=d["price"]-a["price"],
                     label=int(total(a)<total(f)),execution=f["price"],vs_compact=total(d)-total(c),
                     fixed_path=c["path"],feedback_path=a["path"])
        else:
            s.update(pair=f["pair"])
        rows.append(s)
        proofs.append(dict(id=r["id"],plans=plans))
    table={r["id"]:r for r in rows}
    scores=[]
    for t in read_rows(base/"frozen/decisions.jsonl.gz"):
        s=table[t["id"]]
        if "label" not in s:
            continue
        correct=[x==s["label"] for x in t["predictions"]]
        scores.append(dict(t,correct=correct,target=s["label"]))
    jsonl(out/"policies.jsonl.gz",proofs)
    jsonl(out/"outcomes.jsonl",rows)
    jsonl(out/"failures.jsonl.gz",(r for r in rows if r["status"]!="planned" or r.get("regret")))
    jsonl(out/"scores.jsonl",scores)
    jsonl(out/"errors.jsonl",(r for r in scores if not all(r["correct"])))
    return dict(groups={g:summary(v) for g,v in grouped(rows,lambda r:r["group"]).items()},
                models={g:dict(n=len(v),both_correct=sum(all(s["correct"]) for s in v),
                               unstable=sum(not s["stable"] for s in v),positive=sum(s["target"] for s in v))
                        for g,v in grouped(scores,lambda s:s["model"]+"."+s["mode"]).items()})


if __name__=="__main__":
    command(lambda out:replay(out,exp175.BASE),__doc__)
