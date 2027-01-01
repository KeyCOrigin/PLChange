"""One frozen extraction, with an explicit duplicate projection log for both preceding cohorts."""
from collections import Counter
import os
from pathlib import Path
import sys
from ..core.data import ROOT
from .common import command,grouped,jsonl,read_rows
from .exp97 import check_native
from . import exp167,exp169,exp171,exp178,exp182,exp187

BASE=ROOT/"evidence/188-supplement"


def collect(out):
    exp182.verify()
    check_native(exp187.BASE/"plan")
    cache=Path(os.environ["PLC_EIGHTH"])
    inputs=[]
    log=[]
    for repo,rows in grouped(exp187.selection(),lambda r:r["repo"]).items():
        fs=exp167.files(rows,cache)
        log.extend(dict(r,available=r["path"] in fs) for r in rows)
        inputs.append(("188",repo,fs))
    jsonl(out/"availability.jsonl.gz",log)
    return dict(exp169.inventory(out,inputs,extended=True),selected=len(log),
                missing=sum(not r["available"] for r in log))


def summarize(out):
    check_native(BASE/"source")
    raw=read_rows(BASE/"source/inventory.jsonl.gz")
    prior={t["key"] for base in (exp171.BASE,exp178.BASE) for t in exp169.tasks(base)}
    descriptors={r["repo"] for r in read_rows(exp187.BASE/"plan/projects.jsonl") if r["descriptors"]}
    result=exp169.summarize(out,BASE,extended=True)
    path=out/"tasks.jsonl.gz"
    tasks=read_rows(path)
    repeats=[r for r in tasks if r["key"] in prior]
    fresh=[r for r in tasks if r["key"] not in prior]
    jsonl(out/"duplicates.jsonl.gz",repeats)
    jsonl(path,fresh)
    return dict(result,duplicates=len(repeats),new=len(fresh),
                project_programs=sum(t["repo"] in descriptors for t in fresh),
                units=sum(any(f["units"] for f in r["sources"]) for r in raw),
                typed_calls=sum(bool(r["cases"] or r["rejected"]) for r in raw),
                unsupported_files=sum("error" in s for r in raw for s in r["sources"]),
                failures=Counter(s["status"] for r in raw for s in r["rejected"]))


if __name__=="__main__":
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(collect,__doc__)
    else:
        command(summarize,__doc__)
