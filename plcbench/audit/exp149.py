"""Evaluate mirrored local choices. Score solvable cases only, show all abstentions."""
from collections import Counter
from statistics import median

from ..core.data import ROOT
from ..probes.forecast import BASE as FORECAST
from ..probes.local import MODELS
from ..verification.preview import preview
from ..verification.priced import total
from .common import command,grouped,jsonl,read_rows
from .exp97 import check_native
from .exp144 import BASE as OLD,assess,bill
from .exp147 import BASE as HOLDOUT

BASE=ROOT/"evidence/149-evaluation"


def score(out,folder,forecast,prior=False):
    exact=assess(out,folder,preview)
    check_native(forecast/"result")
    time={}
    for m in MODELS:
        rows=read_rows(forecast/m/"scores.jsonl.gz")
        time[m]=dict(prompts=len(rows),sum_ms=round(sum(t["solve_ms"] for t in rows),2),
                     median_ms=median(t["solve_ms"] for t in rows) if rows else None)
    policies=read_rows(out/"policies.jsonl.gz")
    if prior:
        check_native(OLD/"result")
        policies+=read_rows(OLD/"result/policies.jsonl.gz")
    refs={r["id"]:r for r in policies}
    if len(refs)!=len(policies):
        raise ValueError("Repeated task")
    scored=[]
    for r in read_rows(forecast/"result/decisions.jsonl.gz"):
        t=refs[r["id"]]
        if t["group"]!=r["group"]:
            raise ValueError("Changed task")
        if t["status"]!="planned":
            scored.append(dict(r,status=t["status"]))
            continue
        gold=int(bill(t)["gold"]=="feedback")
        costs=[total(t["plans"][name]) for name in ("fixed","feedback")]
        guesses=r["predictions"]
        scored.append(dict(r,status="planned",gold=gold,hits=guesses.count(gold),
                           regret=sum(costs[a]-costs[gold] for a in guesses)))
    stats={}
    for key,rs in grouped(scored,lambda r:".".join((r["group"],r["model"],r["mode"]))).items():
        good=[r for r in rs if r["status"]=="planned"]
        pos=[r for r in good if r["gold"]]
        stats[key]=dict(eligible=len(good),excluded=len(rs)-len(good),
                        correct=sum(r["hits"] for r in good),both=sum(r["hits"]==2 for r in good),
                        stable=sum(r["stable"] for r in good),positives=len(pos),
                        positive_both=sum(r["hits"]==2 for r in pos),extra=sum(r["regret"] for r in good))
    jsonl(out/"models.jsonl.gz",scored)
    jsonl(out/"errors.jsonl.gz",[r for r in scored if r.get("hits")!=2])
    jsonl(out/"scores.jsonl",[dict(key=k,**s) for k,s in stats.items()])
    return dict(new_groups=exact,model_time=time,scored_groups=len(stats))


if __name__=="__main__":
    command(lambda out:score(out,HOLDOUT,FORECAST,True),__doc__)
