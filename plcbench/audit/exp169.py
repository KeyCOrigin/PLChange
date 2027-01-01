"""Scope and slice every eligible unit of the two old cohorts; never select by outcome."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..networks.callgraph import Project
from ..networks.projection import extract
from ..networks.chains import signature
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp167 import old

BASE=ROOT/"evidence/169-cones"


def inventory(out,inputs,*,extended=False):
    rows=[]
    for batch,repo,fs in inputs:
        r=extract(Project(fs),extended=extended)
        rows.append(dict(batch=batch,repo=repo,**r))
    jsonl(out/"inventory.jsonl.gz",rows)
    return dict(repos=len(rows),files=sum(len(r["sources"]) for r in rows))


def key(s):
    return (-int(s["cross_file"]),-int(s["case"]),-int(s["repeated"]),
            -len(s["targets"]),s["file"],s["unit"],s["key"])


def summarize(out,base,*,extended=False):
    check_native(base/"source")
    rows=read_rows(base/"source/inventory.jsonl.gz")
    tasks=[]
    for r in rows:
        for kind in (("blocks","register","wide") if extended else ("blocks","register")):
            seen=set()
            for s in sorted(r["cases"],key=key):
                if s["cohort"]!=kind or s["key"] in seen or len(seen)>=4:
                    continue
                if s["key"]!=signature(s["model"]):
                    raise ValueError("Changed anonymous program")
                seen.add(s["key"])
                uid=signature([r["repo"],s["key"]])
                tasks.append(dict(s,id=uid,repo=r["repo"],batch=r["batch"]))
    jsonl(out/"tasks.jsonl.gz",tasks)
    jsonl(out/"rejected.jsonl.gz",(dict(s,repo=r["repo"]) for r in rows for s in r["rejected"]))
    jsonl(out/"misses.jsonl",(dict(repo=r["repo"],n=len(r["sources"]),
                                  reasons=dict(Counter(s["status"] for s in r["rejected"])))
                             for r in rows if not r["cases"]))
    return dict(repos=len(rows),all_candidates=sum(len(r["cases"]) for r in rows),kept=len(tasks),
                with_tasks=len({r["repo"] for r in tasks}),counts={k:dict(cases=len(v),
                repos=len({t["repo"] for t in v}),models=len({t["key"] for t in v}),
                switch=sum(t["case"] for t in v),multiple=sum(t["repeated"] for t in v),
                cross_file=sum(t["cross_file"] for t in v)) for k,v in grouped(tasks,lambda t:t["cohort"]).items()})


def tasks(base=BASE):
    check_native(base/"result")
    return read_rows(base/"result/tasks.jsonl.gz")


if __name__=="__main__":
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:inventory(out,old()),__doc__)
    else:
        command(lambda out:summarize(out,BASE),__doc__)
