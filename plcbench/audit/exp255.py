"""Post-hoc stress only. Separate the source of observation errors from nuisance phase variation."""
from collections import Counter
from ..core.data import ROOT
from ..observability import distances,bound,collision
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from . import exp244,exp245,exp246,exp249,exp250,exp251

BASE=ROOT/"evidence/255-reliability"


def cohorts():
    yield "historical",exp244.BASE,exp245.BASE,exp246.BASE
    yield "transfer_replay",exp249.BASE,exp250.BASE,exp251.BASE


def evaluate(source,capture,policy):
    check_native(policy/"result")
    locked={(r["id"],r["hold"]):r for r in read_rows(policy/"result/routes.jsonl.gz")}
    for info,bank in exp246.banks(source,capture):
        for hold in range(1,9):
            for fault in ("clean","drop","glitch"):
                table=distances(bank,hold,fault)
                answers={mode:bound(table,mode) for mode in ("known","hidden","drifting")}
                assert answers["known"]["gap"]>=answers["hidden"]["gap"]>=answers["drifting"]["gap"]
                if hold in (1,3) and fault=="clean":
                    r=locked.pop((info["id"],hold))
                    for mode,key in (("known","decision"),("hidden","unverified")):
                        assert (answers[mode]["gap"]>=3)==(r[key]["status"]=="planned")
                for mode,v in answers.items():
                    yield dict(info,hold=hold,fault=fault,phase=mode,**v)
    assert not locked


def run(out):
    rows=[]
    witnesses=[]
    result={}
    for batch,source,capture,policy in cohorts():
        for r in evaluate(source,capture,policy):
            proof=r.pop("proof")
            rows.append(dict(r,batch=batch))
            if r["gap"]<=2:
                witnesses.append(dict(id=r["id"],hold=r["hold"],phase=r["phase"],fault=r["fault"],
                                  reports=[[tag,i,j,x,y,collision(x,y,1)] for d,tag,i,j,x,y in proof]))
    for batch,v in grouped(rows,lambda r:r["batch"]).items():
        for group,sub in grouped(v,lambda r:"aux" if r["cohort"]=="parallel" else "linked").items():
            focus=[r for r in sub if r["hold"]==3]
            result[batch+"."+group]={k:dict(n=len(s),clean=sum(t["gap"]>0 for t in s),
                   one=sum(t["gap"]>=3 for t in s),two=sum(t["gap"]>=5 for t in s))
                   for k,s in grouped(focus,lambda r:r["phase"]+"."+r["fault"]).items()}
    jsonl(out/"grid.jsonl.gz",rows)
    jsonl(out/"collisions.jsonl.gz",witnesses)
    jsonl(out/"sweep.jsonl",(dict(batch=b,group=g,hold=h,fault=f,phase=p,n=len(v),gap=Counter(t["gap"] for t in v))
           for (b,g,h,f,p),v in grouped(rows,lambda r:(r["batch"],"aux" if r["cohort"]=="parallel" else "linked",
                                                        r["hold"],r["fault"],r["phase"])).items()))
    return result


if __name__=="__main__":
    command(run,__doc__)
