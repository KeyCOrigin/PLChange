"""Offline binary screening on historical repairs. Include both label orders and unlocalized warnings."""
from collections import Counter
import os
from pathlib import Path
import sys
from ..core.data import ROOT,read
from ..probes.hypotheses import replay
from ..probes.local import MODELS
from ..correction import screen,margin,FIELDS,SYSTEM
from .common import command,read_rows,jsonl,grouped,ratio
from .exp97 import check_native
from . import exp241,exp242

BASE=ROOT/"evidence/243-screens"


def scores(name,keys):
    info=read(BASE/name/"run.json")
    if ((info["name"],info["revision"])!=MODELS[name] or info["system"]!=SYSTEM or
        info["source"]!=read(exp242.BASE/"result/summary.json")["source"] or
        info["artifacts"]!=read(ROOT/"evidence/95-collab"/name/"run.json")["artifacts"]):
        raise ValueError("run drift")
    data=read_rows(BASE/name/"scores.jsonl.gz")
    if len(data)!=len(keys) or set(r["key"] for r in data)!=keys:
        raise ValueError("missing input")
    for r in data:
        assert replay(r["steps"],FIELDS)==r["proposals"]
    return {r["key"]:r["steps"][0]["logits"][0] for r in data}


def tabulate(rows):
    results={}
    for key in rows[0]["pred"]:
        tp=sum(r["pred"][key][0] for r in rows)
        fp=sum(r["pred"][key][1] for r in rows)
        n=len(rows)
        strict=sum(r["pred"][key]==[True,False] for r in rows)
        results[key]=dict(pairs=n,tp=tp,fp=fp,tn=n-fp,fn=n-tp,accuracy=(tp+n-fp)/(2*n),
                          precision=ratio(tp,tp+fp),recall=tp/n,both=strict,pair_accuracy=strict/n)
    return results


def run(out):
    exp241.verify()
    check_native(exp242.BASE/"result")
    pairs=read_rows(exp242.BASE/"result/pairs.jsonl")
    keys={k for r in pairs for t in r["versions"].values() for k in t["keys"]}
    cache={n:scores(n,keys) for n in MODELS}
    rows=[]
    for r in pairs:
        section,views,full=exp242.inspect(exp242.pair(r))
        assert section==r["section"]
        pred={}
        details=[]
        for version,(view,lines),all_st in zip(exp242.VERSIONS,views,full,strict=True):
            files=[[i,n,k] for i,s in all_st.items() for n,k in screen(s)]
            excerpt=list(screen(view))
            d=dict(file=bool(files),local=bool(excerpt),hit=any(n in lines for n,k in excerpt))
            detail=dict(alerts=files,local=excerpt)
            for name,logits in cache.items():
                v=[logits[k] for k in r["versions"][version]["keys"]]
                detail[name]=margin(v)
                d[name]=margin(v)>0
                d[name+"_direct"]=v[0][1]>v[0][0]
                d[name+"_reverse"]=v[1][0]>v[1][1]
            for k,b in d.items():
                pred.setdefault(k,[]).append(b)
            details.append(detail)
        rows.append(dict(id=r["id"],repo=r["repo"],category=r["category"],pred=pred,details=details))
    jsonl(out/"predictions.jsonl",rows)
    jsonl(out/"failures.jsonl",(dict(id=r["id"],rule=k,miss=not v[0],false_alarm=v[1])
          for r in rows for k,v in r["pred"].items() if v!=[True,False]))
    for k in ("repo","category"):
        jsonl(out/(k+".jsonl"),[dict(group=g,scores=tabulate(v)) for g,v in grouped(rows,lambda t:t[k]).items()])
    return tabulate(rows)


if __name__=="__main__":
    if "--generate" in sys.argv:
        from ..probes.propose_local import inference
        exp241.verify()
        name=sys.argv[-1]
        inference(BASE/name,name,"mps",Path(os.environ["PLC239"])/"model",FIELDS,SYSTEM)
    else:
        command(run,__doc__)
