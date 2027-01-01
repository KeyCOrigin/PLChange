"""Replay known sources without using line numbers or manual timers for extraction."""
from collections import Counter
import os
from pathlib import Path
import sys

from ..core.data import ROOT
from ..networks.capfeed import PIN
from ..networks.callgraph import Project
from ..networks.intake import git_id
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp123 import BLOB

BASE=ROOT/"evidence/140-binding"


def source_files():
    for label,env,pins in [("cap","PLC_CACHE_FOURTH",PIN),("aoi","PLC_CACHE_NEW",[("AOI.st",BLOB)])]:
        files={}
        for name,blob in pins:
            raw=(Path(os.environ[env])/blob).read_bytes()
            if git_id(raw)!=blob:
                raise ValueError("Input object changed")
            files[name]=raw
        yield label,files


def extract(out):
    records=[]
    for name,files in source_files():
        p=Project(files)
        records.append(dict(project=name,files=p.sources,timers=list(p.timers())))
    jsonl(out/"paths.jsonl.gz",records)
    return dict(projects=len(records))


def run(out):
    check_native(BASE/"extraction")
    targets={("cap",508):1000,("cap",509):1000,("cap",513):3000,("aoi",386):1000}
    counts=Counter()
    rows=[]
    for project in read_rows(BASE/"extraction/paths.jsonl.gz"):
        for t in project["timers"]:
            counts[t["status"]]+=1
            key=project["project"],t["line"]
            if key in targets and (key[0]=="aoi" or t["file"]==PIN[-1][0]):
                target=targets.pop(key)
                rows.append(dict(project=key[0],expected=target,**t,
                                 literal=t["status"]=="literal" and target==t["ms"],
                                 local=target==t["ms"] and not t["route"],
                                 matched=target==t["ms"]))
    if targets:
        raise ValueError("Missing control")
    jsonl(out/"controls.jsonl",rows)
    jsonl(out/"failures.jsonl",[t for t in rows if not t["matched"]])
    return dict(controls=len(rows),all_status=dict(counts),
                scores={k:sum(r[k] for r in rows) for k in ("literal","local","matched")})


if __name__=="__main__":
    flag="--extract" in sys.argv
    if flag:
        sys.argv.remove("--extract")
    command(extract if flag else run,__doc__)
