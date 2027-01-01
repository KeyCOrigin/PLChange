"""Post-hoc coverage of a uniquely bound scalar actual, direct PROGRAM calls and compact address syntax."""
from collections import Counter
from pathlib import Path
import os
import sys
from ..core.data import ROOT
from ..entry import extract
from ..networks.trials import actions
from . import exp167,exp203,exp205,exp218,exp219,dual
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/232-entries"


def collect(out):
    rows=[]
    unique=[]
    additions=grouped(read_rows(BASE/"supplement.jsonl"),lambda t:t["repo"])
    old={(t["repo"],d["key"]) for t in exp205.inventory(exp219.BASE)
         for k in ("cases","controls","conditional") for d in t[k]}
    commits={t["repo"]:t["commit"] for t in exp203.selected(exp218.BASE)}
    for repo,fs,_ in exp203.projects(exp218.BASE):
        add=additions.get(repo,[])
        assert all(r["commit"]==commits[repo] for r in add)
        extra=exp167.files(add,Path(os.environ["PLC_PATCH"]))
        assert len(extra)==len(add)
        for mode in ("full","no_alias","no_program","no_address","capped"):
            for t in extract(fs if mode=="capped" else fs|extra,aliases=mode!="no_alias",
                             programs=mode!="no_program",addresses=mode!="no_address"):
                t=dict(t,repo=repo,mode=mode)
                rows.append(t)
                if (mode=="full" and t["status"]=="eligible" and (repo,t["key"]) not in old
                        and t["cohort"]!="single"):
                    unique.append(t)
                    old.add((repo,t["key"]))
    jsonl(out/"ablation.jsonl.gz",rows)
    jsonl(out/"new.jsonl.gz",unique)
    jsonl(out/"failures.jsonl.gz",(t for t in rows if t["mode"]=="full" and t["status"]!="eligible"))
    return dict(new=Counter(("conditional." if t["environment"] else "local.")+t["cohort"] for t in unique),
                supplemental=sum(map(len,additions.values())),
                matched={k:sum(any(r.get("key")==t["key"] and r["repo"]==t["repo"] for r in v)
                               for t in unique) for k,v in grouped(rows,lambda d:d["mode"]).items()})


def jobs():
    check_native(BASE/"source")
    for r in read_rows(BASE/"source/new.jsonl.gz"):
        m=r["model"]
        for j in actions(m):
            yield dict(repo=r["repo"],kind="controlled",model=m,job=j)
        if len(r["task"])==1 and r["task"][0]["us"] and r["task"][0]["us"]%1000==0:
            dt=r["task"][0]["us"]//1000
            for word in sorted({0,(1<<len(m["ports"]))-1}):
                yield dict(repo=r["repo"],kind="nominal",model=m,
                           job=dict(cut=100,times=[dt*i for i in range(1500)],signals=[word]*1500))


def score(out,rows):
    return {k:dict(n=len(v),active=sum(any(x&15 for x in r["python"]) for r in v))
            for k,v in grouped(rows,lambda r:r["repo"]+"."+r["kind"]).items()}


if __name__=="__main__":
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(collect,__doc__)
    else:
        dual.main(BASE,jobs,score)
