"""Meter retrieval of equivalent outcome families alongside policy synthesis."""
from ..core.data import ROOT
from ..verification.priced import audit,compare,reduce_actions,total
from .common import command,read_rows,jsonl
from .exp97 import check_native
from .exp125 import labels
from .exp128 import BASE as PREV,source,views

BASE = ROOT/"evidence/128b-reduce"


def compare_use(plan):
    fixed,tree = plan["fixed"],plan["feedback"]
    delta = fixed["price"]-tree["price"]
    extra = tree["work"]-fixed["work"]
    first = max(1,extra//(1000*delta)+1) if delta>0 else None
    return dict(benefit=delta,extra=extra,first=first,
                savings={str(n):total(fixed,n)-total(tree,n) for n in (1,10,100)})


def run(out):
    check_native(PREV)
    prior = {r["id"]:r["results"] for r in read_rows(PREV/"policies.jsonl.gz") if r["test"]=="all"}
    rows,details = {},[]
    for k,r,bank in source(False,prior):
        table,costs = views(bank)
        y = labels(r)
        smaller,bills,work = reduce_actions(y,table,costs)
        result = compare(y,smaller,bills)
        for name,p in result.items():
            audit(y,table,costs,p)
            if p["price"]!=prior[k][name]["price"]:
                raise ValueError("Compression altered optimal cost")
            p["work"] += work
        details.append(dict(id=k,policies=result,preprocess=work,actions=sorted(smaller)))
        rows[r["template"][:6]] = dict(before=len(table),after=len(smaller),
                original=compare_use(prior[k]),reduced=compare_use(result),
                reduced_work={name:p["work"] for name,p in result.items()},
                original_work={name:p["work"] for name,p in prior[k].items()})
    if len(rows)!=len(prior):
        raise ValueError("Incomplete reductions")
    jsonl(out/"policies.jsonl.gz",details)
    jsonl(out/"losses.jsonl.gz",(dict(key=k,**v) for k,v in rows.items()
                                  if v["original"]["savings"]["1"]<=0))
    return rows


if __name__=="__main__":
    command(run,__doc__)
