"""Offline entry-point acceptance on source projections, intervention menus and two price baselines."""
from ..verification.scancheck import summary,decision,trial,demo
from ..verification.compact import fixed
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp196,exp197


def run(out):
    check_native(exp197.BASE/"result")
    check_native(exp196.BASE/"source")
    status=read_rows(exp197.BASE/"result/cases.jsonl")
    if any(r["status"]!="agreed" for r in status):
        raise ValueError("unverified projection")
    inventory=read_rows(exp196.BASE/"source/inventory.jsonl.gz")
    jsonl(out/"inventory.jsonl.gz",(summary(r) for r in inventory))
    samples=[demo(mode,True,True) for mode in ("known","stable","vary")]
    jsonl(out/"stress.jsonl.gz",samples)
    rows=[]
    for t in exp169.tasks(exp196.BASE):
        for view in ("end","event"):
            b=trial(t,view)
            r=decision(b,len(t["targets"]),"graph",True,True)
            if r["status"]=="planned" and r["prices"]["fixed"]!=fixed(b,len(t["targets"]))["price"]:
                raise ValueError("price")
            rows.append(dict(r,id=t["id"],repo=t["repo"],unit=t["unit"],view=view,group=t["cohort"]))
    jsonl(out/"trials.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",(r for r in rows if r.get("regret") or r["status"]!="planned"))
    return dict(demo={s["phase"]:s["decision"]["prices"] for s in samples},
                regression={g:dict(n=len(v),solved=sum(t["status"]=="planned" for t in v),
                                   misses=sum(bool(t.get("regret")) for t in v))
                            for g,v in grouped(rows,lambda t:t["group"]+"."+t["view"]).items()})


if __name__=="__main__":
    command(run,__doc__)
