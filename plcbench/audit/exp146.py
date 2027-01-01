"""Frozen project extraction. The only network mode is --download, never part of replay."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys

from ..core.data import ROOT
from ..networks.callgraph import Project
from ..networks.capfeed import circuit
from ..networks.chains import shape,signature
from ..networks.intake import fetch,git_id
from ..networks.linkage import scan
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp124 import samples
from .exp139 import selection
from .exp142 import BASE as HISTORY

BASE=ROOT/"evidence/146-projects"


def cache():
    return Path(os.environ["PLC_PROJECTS"])


def download(fileset=None):
    cache().mkdir(exist_ok=True,parents=True)
    inputs=selection() if fileset is None else fileset
    with ThreadPoolExecutor(6) as pool:
        n=0
        for i,x in enumerate(pool.map(lambda r:fetch(r,cache()),inputs),1):
            n+=x
            if i%50==0 or i==len(inputs):
                print(i,n,len(inputs),flush=True)


def extract(out,fileset=None):
    rows=[]
    for name,files in grouped(selection() if fileset is None else fileset,lambda t:t["repo"]).items():
        local={}
        missing=[]
        for t in files:
            path=cache()/t["blob"]
            if not path.is_file():
                missing.append(t["path"])
                continue
            raw=path.read_bytes()
            if git_id(raw)!=t["blob"] or len(raw)!=t.get("size",len(raw)):
                raise ValueError("Wrong public source")
            local[t["path"]]=raw
        rows.append(dict(repo=name,revision=files[0]["commit"],prior_owner=files[0]["prior_owner"],
                         missing=missing,**scan(Project(local))))
    jsonl(out/"projects.jsonl.gz",rows)
    return dict(projects=len(rows),files=sum(len(p["sources"]) for p in rows),
                missing=sum(len(p["missing"]) for p in rows))


def choose(slices):
    keys=set()
    for s in sorted(slices,key=lambda t:(-t["width"],t["file"],t["lines"])):
        if s["status"]=="unresolved" or s["key"] in keys:
            continue
        keys.add(s["key"])
        yield s
        if len(keys)>=4:
            return


def run(out,base=BASE):
    check_native(base/"extraction")
    check_native(HISTORY/"extraction")
    seen={s["topology"] for mode in (False,True,"fourth") for s in samples(mode)}
    seen.update(s["shape"] for r in read_rows(HISTORY/"extraction/inventory.jsonl.gz") for s in r["slices"])
    seen.update(shape(circuit(m)) for m in ("gated","loose"))
    rows=read_rows(base/"extraction/projects.jsonl.gz")
    cases=[]
    timers=[]
    losses=[]
    projects=[]
    for r in rows:
        repo=r["repo"]
        sources=r["sources"]
        subset=list(choose(r["slices"]))
        for s in subset:
            identity=signature([repo,s["key"]])
            cases.append(dict(id=identity,repo=repo,prior_owner=r["prior_owner"],novel=s["shape"] not in seen,**s))
        for t in r["timers"]:
            files={t["file"],*(u["file"] for u in t["steps"])}
            timers.append(dict(repo=repo,cross_file=len(files)>1,**t))
        record=dict(repo=repo,files=len(sources),parsed=sum(bool(s["units"]) for s in sources),
                    errors=sum("error" in s for s in sources),missing=len(r["missing"]),
                    timers=len(r["timers"]),slices=len(r["slices"]),kept=len(subset))
        projects.append(record)
        if not subset or record["missing"] or record["errors"]:
            losses.append(record)
    known=[t for t in timers if t["ms"] is not None]
    scopes={(r["repo"],r["file"],r["unit"],r["name"],r["line"]) for r in timers}
    for name,records in (("cases",cases),("coverage",projects),("timers",timers),("skipped",losses),
                         ("unbound",[r for r in timers if r["ms"] is None])):
        jsonl(out/f"{name}.jsonl.gz",records)
    return dict(repos=len(rows),parsed_files=sum(r["parsed"] for r in projects),
                failed_files=sum(r["errors"] for r in projects),timer_repos=sum(bool(r["timers"]) for r in projects),
                timer_sites=len(scopes),timer_routes=len(timers),ms=len(known),
                known_status=dict(Counter(t["status"] for t in known)),known_cross=sum(t["cross_file"] for t in known),
                known_cross_repos=len({t["repo"] for t in known if t["cross_file"]}),
                missing_status=dict(Counter(t["status"] for t in timers if t["ms"] is None)),
                slice_status=dict(Counter(s["status"] for r in rows for s in r["slices"])),
                slices=sum(r["slices"] for r in projects),projects_with_slices=sum(bool(r["slices"]) for r in projects),
                cases=len(cases),widths=dict(Counter(s["width"] for s in cases)),novel=sum(s["novel"] for s in cases),
                included_repos=len({s["repo"] for s in cases}),distinct_shapes=len({s["shape"] for s in cases}),
                distinct_novel_shapes=len({s["shape"] for s in cases if s["novel"]}),
                new_owners=len({s["repo"] for s in cases if not s["prior_owner"]}))


if __name__=="__main__":
    if sys.argv[1:]==["--download"]:
        download()
    else:
        flag="--extract" in sys.argv
        if flag:
            sys.argv.remove("--extract")
        command(extract if flag else run,__doc__)
