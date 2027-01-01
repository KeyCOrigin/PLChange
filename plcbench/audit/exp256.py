"""Compare joint interleaved planning against phase-first and phase-free policies on recorded signals."""
from collections import Counter
from ..core.data import ROOT
from ..chooser import choose
from ..interleave import plan,replay,prepare
from ..verification.priced import catalogue
from ..verification.portfolio import decide,offers
from .common import command,grouped,jsonl
from . import exp236,exp246,exp255

BASE=ROOT/"evidence/256-interleave"


def trials():
    for batch,source,capture,_ in exp255.cohorts():
        for meta,bank in exp246.banks(source,capture):
            yield dict(meta,batch=batch),exp246.encode(bank,3)
    for meta,b,_ in exp236.banks():
        if meta["hold"]==3:
            yield dict(meta,batch="single_controller",id=meta["modes"][0]+str(meta["delay"])),b


def compare(bank,fees):
    table,costs=catalogue(bank,3)
    groups,prices,work=prepare(table,costs)
    _,proof=choose(bank,3)
    choices=list(offers(proof))
    for errors in (0,1):
        previous=0
        for fee in sorted(fees):
            baseline=decide(proof,fee,quality="one_flip" if errors else "trusted")
            result=plan(groups,prices,fee,errors)
            audit=replay(table,costs,fee,errors,result)
            assert baseline["status"]==result["status"]
            if result["bound"]:
                price,reads,actions=result["bound"]
                assert previous<=price<=baseline["price"]
                previous=price
                saving=baseline["price"]-price
            else:
                saving=0
            yield dict(fee=fee,errors=errors,old=baseline,policy=result,audit=audit,offers=choices,
                       reduction=work,saving=saving)


def run(out):
    rows=[]
    for info,bank in trials():
        rows.extend(dict(info,**v) for v in compare(bank,(20,200,400,5000)))
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"collisions.jsonl.gz",(dict(id=r["id"],**r["audit"]) for r in rows if
                                     r["fee"]==20 and r["errors"]==0 and not r["policy"]["bound"]))
    return {k:dict(cases=len({r["id"] for r in v}),tests=len(v),strict=sum(r["saving"]>0 for r in v),
                   solved=sum(r["policy"]["status"]=="planned" for r in v),
                   routes=Counter(t["old"].get("method","unresolved") for t in v),
                   contingent=sum(t["policy"]["tree"] is not None and t["policy"]["bound"][1]>0 and
                                  t["policy"]["tree"]["action"]!="phase" for t in v))
            for k,v in grouped(rows,lambda r:r["batch"]).items()}


if __name__=="__main__":
    command(run,__doc__)
