"""Add one paid threshold on a standard timer's elapsed value. Retain the old channel and choices."""
from collections import Counter
from ..core.data import ROOT
from ..networks.flow import TIMED
from ..networks.chains import signature
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp236,exp244,exp246,exp264

BASE=ROOT/"evidence/265-thresholds"


def extra(bank,ages,stage,threshold,hold):
    result={}
    for tag,(job,groups) in bank.items():
        updated=[]
        for lag,group in zip((0,6),groups,strict=True):
            raw=ages[tag,lag]
            pattern=[]
            for traces,values in zip(group[0],raw+[raw[0]],strict=True):
                bits=exp236.latch([int(x>=threshold) for x in values[stage]],hold)
                pattern.append("".join(str(int(x)+2*int(b)) for x,b in zip(traces,bits,strict=True)))
            updated.append([pattern])
        result[tag]=[job,updated]
    return result


def sources():
    for d in ("result","capture"):
        check_native(exp264.BASE/d)
    bad={r["id"] for r in read_rows(exp264.BASE/"result/failed.jsonl.gz")}
    data=grouped(read_rows(exp264.BASE/"capture/paths.jsonl.gz"),lambda r:r["id"])
    for batch,source,capture in exp264.cohorts():
        cases={t["id"]:t for t in exp244.cases(source)}
        for meta,raw in exp246.banks(source,capture):
            key=meta["id"]
            if key in bad:
                continue
            ages={}
            for r in data[key]:
                a=r["action"]
                tag="{}_{}_{}".format(a["start"],a["word"],int(a["pulse"]))
                ages[tag,a["lag"]]=r["elapsed"]
            yield dict(meta,batch=batch,mode=cases[key]["mode"]),cases[key],exp246.encode(raw,3),ages


def score(v):
    return (v.get("price",10**15),v.get("rounds",0))


def run(out):
    rows=[]
    winners=[]
    certificates=[]
    for meta,t,b,ages in sources():
        first=exp246.judge(b)
        best=first
        sensor=None
        cache={signature(b):first}
        for j,ty in enumerate(t["model"]["stages"]):
            if ty not in TIMED:
                continue
            for steps in (1,3,8,32):
                threshold=meta["dt"]*steps
                for hold in (1,3):
                    trial=extra(b,ages,j,threshold,hold)
                    k=signature(trial)
                    if k not in cache:
                        cache[k]=exp246.judge(trial)
                    tested=cache[k]
                    config=dict(stage=j,threshold=threshold,hold=hold)
                    if score(tested["decision"])[0]>score(first["decision"])[0]:
                        raise ValueError("optional probe cannot break an existing policy")
                    rows.append(dict(id=t["id"],sensor=config,hash=k,decision=tested["decision"]))
                    if score(tested["decision"])[0]<score(best["decision"])[0]:
                        best=tested
                        sensor=config
        category=("unresolved" if best["decision"]["status"]!="planned" else
                  "rescued" if first["decision"]["status"]!="planned" else "cheaper" if sensor else "unchanged")
        winners.append(dict(meta,sensor=sensor,base=first["decision"],selected=best["decision"],
                            outcome=category,unique=len(cache),planning=sum(r["decision"]["work"] for r in cache.values())))
        certificates.append(dict(id=t["id"],**best))
    jsonl(out/"trials.jsonl.gz",rows)
    jsonl(out/"optimal.jsonl",winners)
    jsonl(out/"proofs.jsonl.gz",certificates)
    jsonl(out/"failures.jsonl",[r for r in winners if r["outcome"]=="unresolved"])
    return dict(grid=len(rows),groups={k:Counter(r["outcome"] for r in v)
                for k,v in grouped(winners,lambda r:r["batch"]+(".aux" if r["cohort"]=="parallel" else ".linked")).items()})


if __name__=="__main__":
    command(run,__doc__)
