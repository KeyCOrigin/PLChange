"""Tariffs, faulty context and offline predictor stability on the archived price frontiers."""
from collections import Counter
from itertools import product
from ..verification.portfolio import decide,split
from ..verification.priced import catalogue
from ..core.data import ROOT,dump
from . import exp211,exp212
from .exp97 import check_native
from .common import command,jsonl,grouped,read_rows

BASE=ROOT/"evidence/213-reliability"


def wrong_site(plan,table,world,other):
    """A wrong phase report changes the decoder. Look for a trace leading to an incorrect diagnosis."""
    if "fixed" in plan:
        for label in range(4):
            if label==world:
                continue
            hits=[table[k][label]&other[k][world] for k in plan["fixed"]]
            if all(hits):
                return dict(label=label,path=list(zip(plan["fixed"],map(min,hits))))
        return
    def visit(node,prefix):
        if "stage" in node:
            if node["stage"]!=world:
                return dict(label=node["stage"],path=prefix)
            return
        k=node["test"]
        for state,child in node["branches"].items():
            codes=sorted(other[k][world])
            code=next((x for x in codes if sum((x in group)<<i for i,group in enumerate(table[k]))==int(state)),None)
            if code is not None:
                result=visit(child,prefix+[(k,code)])
                if result:
                    return result
    return visit(plan["tree"],[])


def run(out):
    check_native(exp212.BASE/"result")
    check_native(exp211.BASE/"result")
    rows=read_rows(exp212.BASE/"result/frontiers.jsonl.gz")
    flips=[]
    prices=[]
    labels={}
    failures=[]
    for r,(meta,b) in zip(rows,exp212.panels(),strict=True):
        assert r["meta"]==meta
        if meta["phase"]!="stable":
            continue
        proof=r["proof"]
        t=decide(proof)
        assert t.get("method")==r["selected"].get("method")
        # Reproduce the original JSON key-order tie failure.
        candidates=proof["hidden"]["plans"]
        if t.get("method")=="fixed" and candidates["feedback"]["price"]==t["price"]:
            failures.append(dict(meta=meta,before=list(candidates)[0],after=t["method"]))
        for fee,quality in product((0,20,100,1000,5000,25000,100000),("trusted","one_flip","unverified")):
            target=decide(proof,fee,quality=quality)
            prices.append(dict(meta=meta,fee=fee,quality=quality,choice=target.get("method","unresolved"),
                               price=target.get("price")))
            if meta["tag"]=="earlier_holdout" and quality=="trusted":
                labels[dump({k:v for k,v in meta.items() if k!="tag"}),fee]=target.get("method")
        if t.get("method")=="observe":
            tabs=[catalogue(v,4)[0] for v in split(b)]
            for i,method in enumerate(t["branches"]):
                p=proof["seen"][i]["plans"][method]
                for world in range(4):
                    hit=wrong_site(p,tabs[i],world,tabs[1-i])
                    flips.append(dict(meta=meta,used=i,true_phase=1-i,world=world,wrong=hit))
    scores=[]
    for row in read_rows(exp211.BASE/"result/forecasts.jsonl.gz"):
        correct=labels[dump(row["meta"]),row["fee"]]
        hits=row["predictions"].count(correct)
        scores.append(dict(row,answer=correct,hits=hits))
    jsonl(out/"fees.jsonl.gz",prices)
    jsonl(out/"order_failures.jsonl",failures)
    jsonl(out/"wrong_phase.jsonl.gz",flips)
    jsonl(out/"predictions.jsonl",scores)
    return dict(tie_repairs=len(failures),wrong_worlds=sum(bool(t["wrong"]) for t in flips),worlds=len(flips),
                vulnerable=len({dump(t["meta"]) for t in flips if t["wrong"]}),
                observe={k:Counter(str(r["fee"]) for r in v if r["choice"]=="observe")
                         for k,v in grouped(prices,lambda r:r["quality"]).items()},
                accuracy={k:dict(n=len(v),correct=sum(r["hits"] for r in v),all3=sum(r["hits"]==3 for r in v),
                          stable=sum(r["stable"] for r in v),labels=Counter(r["answer"] for r in v))
                          for k,v in grouped([r for r in scores if r["answer"]],lambda r:r["model"]).items()})


if __name__=="__main__":
    command(run,__doc__)
