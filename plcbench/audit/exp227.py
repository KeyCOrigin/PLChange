"""Known public parent/fix pair, retrospective corpus screen."""
from collections import Counter
from pathlib import Path
import os
from ..core.data import ROOT
from ..method_scan import inspect
from ..networks.catalog import ERRORS
from .common import command,read_rows,jsonl,grouped
from . import exp167,exp203,exp218

BASE=ROOT/"evidence/227-methods"


def run(out):
    rows=[]
    misses=[]
    for record in read_rows(BASE/"pair.jsonl"):
        raw=exp167.files([record],Path(os.environ["PLC_PATCH"]))[record["path"]]
        plain=list(inspect(raw,allow_clear=False))
        for r in inspect(raw):
            if r not in plain:
                misses.append(dict(version=record["role"],before=[v for v in plain if v["method"]==r["method"]],after=r))
            rows.append(dict(batch=record["role"],repo=record["repo"],file=record["path"],**r))
    old={r["method"]:r["ms"] for r in rows if r["batch"]=="parent" and r["status"]=="stack_timeout"}
    new={r["method"]:r["ms"] for r in rows if r["batch"]=="merged" and r["status"]=="owner_feed"}
    assert len(old)==3 and all(new.get(k)==v for k,v in old.items())
    assert not any(r["batch"]=="merged" and r["status"]=="stack_timeout" for r in rows)
    stats=Counter()
    errors=[]
    for tag,base in (("historic",exp203.BASE),("posthoc",exp218.BASE)):
        for repo,files,_ in exp203.projects(base):
            for path,raw in files.items():
                if not path.lower().endswith(".tcpou"):
                    continue
                stats[tag]+=1
                try:
                    matches=list(inspect(raw))
                    rows.extend(dict(batch=tag,repo=repo,file=path,**r) for r in matches)
                except ERRORS as exc:
                    errors.append(dict(repo=repo,file=path,error=type(exc).__name__))
    jsonl(out/"first_misses.jsonl",misses)
    jsonl(out/"findings.jsonl",rows)
    jsonl(out/"parse_failures.jsonl",errors)
    return dict(recovered=len(misses),files=stats,errors=len(errors),signals={k:Counter(r["status"] for r in v)
                for k,v in grouped(rows,lambda t:t["batch"]).items()})


if __name__=="__main__":
    command(run,__doc__)
