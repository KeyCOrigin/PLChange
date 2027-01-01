"""Paired one/three scan experiment. Keep unresolved projects and complete collision witnesses."""
from collections import Counter
from ..core.data import ROOT
from ..chooser import choose
from ..verification.portfolio import split,decide
from ..verification.routing import verify
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp233,exp236,exp244,exp245

BASE=ROOT/"evidence/246-rehearsal"


def banks(source,capture):
    for d in ("capture","result"):
        check_native(capture/d)
    excluded={r["id"] for r in read_rows(capture/"result/agreement.jsonl") if r["errors"]}
    data=grouped(read_rows(capture/"capture/paths.jsonl.gz"),lambda r:r["id"])
    for t in exp244.cases(source):
        if t["id"] in excluded:
            continue
        dt,src=exp245.clock(t)
        end=len(t["targets"])-1
        bank={}
        for (start,word,pulse),v in grouped(data[t["id"]],lambda r:tuple(
                r["action"][k] for k in ("start","word","pulse"))).items():
            assert [r["action"]["lag"] for r in v]==[0,6]
            # Every action pays the longest simulation, even if phase becomes known.
            times=[dt*i for i in range(start-2,start+14)]
            raw=[[[x&1|((x>>end)&1)<<1 for x in p[-8:]] for p in r["paths"]] for r in v]
            bank[f"{start}_{word}_{int(pulse)}"]=[dict(times=times,cut=8),raw]
        yield dict(id=t["id"],repo=t["repo"],cohort=t["cohort"],clock=src,dt=dt,
                   ports=len(t["inputs"]),complete=t["complete"],width=end+1),bank


def encode(bank,length):
    return exp233.add_control({tag:[job,[[[exp236.latch(p,length) for p in row]] for row in raw]]
                               for tag,(job,raw) in bank.items()})


def judge(bank):
    t,p=choose(bank,3)
    verify(bank,3,p["hidden"]["plans"])
    for v,b in zip(p["seen"],split(bank),strict=True):
        verify(b,3,v["plans"])
    return dict(decision=t,unverified=decide(p,20,quality="unverified"),
                expensive=decide(p,5000),triple=decide(p,20,quality="one_flip"),proof=p)


def analyze(out,source,capture):
    rows=[]
    losses=[]
    for info,bank in banks(source,capture):
        for length in (1,3):
            result=judge(encode(bank,length))
            rows.append(dict(info,hold=length,actions=len(bank),**result))
            if result["decision"]["status"]!="planned":
                losses.append(dict(info,hold=length,pair=result["proof"]["hidden"]["plans"]["fixed"]["pair"]))
    jsonl(out/"routes.jsonl.gz",rows)
    jsonl(out/"unresolved.jsonl",losses)
    result={}
    for group,v in grouped(rows,lambda r:"auxiliary" if r["cohort"]=="parallel" else "linked").items():
        by=grouped(v,lambda r:r["id"])
        transitions=Counter("".join("Y" if a["decision"]["status"]=="planned" else "N" for a in pair)
                            for pair in by.values())
        result[group]=dict(cases=len(by),repos=len({r["repo"] for r in v}),paired=transitions,
                           routes={str(k):Counter(t["decision"].get("method","unresolved") for t in vs)
                                   for k,vs in grouped(v,lambda r:r["hold"]).items()})
    return result


if __name__=="__main__":
    command(lambda out:analyze(out,exp244.BASE,exp245.BASE),__doc__)
