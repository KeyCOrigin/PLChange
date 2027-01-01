"""Additional unseen ST/TwinCAT cohort, excluding indexed and tree objects from the first pass."""
from collections import Counter,defaultdict
from pathlib import PurePosixPath
import re

from ..core.data import ROOT,sha
from .common import command,read_rows,jsonl
from . import exp139,exp177,exp182

BASE=ROOT/"evidence/187-intake"
SUFFIX=(".st",".tcpou",".tcgvl",".gvl")
PROJECT=(".project",".plcproj",".tsproj",".projectarchive",".pro",".plcopen.xml",".smc2",".apj")


def registry():
    reg,owners=exp177.registry()
    for p in read_rows(exp177.BASE/"index.jsonl.gz"):
        for r in p["items"]:
            owners.add(r["repo"].split("/")[0].lower())
            reg["repos"].add(sha(r["repo"].lower().encode()))
            reg["blobs"].add(r["blob"])
    for t in read_rows(exp177.BASE/"trees.jsonl.gz"):
        reg["blobs"].update(f["blob"] for f in t["files"])
    return reg,owners


def eligible(repo,r):
    path=repo+"/"+r["path"]
    return (exp177.valid(r["path"],r["blob"]) and r["path"].lower().endswith(SUFFIX)
            and not exp182.SKIP.search(path) and not exp139.EXCLUDE.search(path))


def rank(pages):
    reg,owners=registry()
    log=Counter()
    hits=defaultdict(set)
    votes=defaultdict(set)
    for page in pages:
        for r in page["items"]:
            repo=r["repo"]
            ref=re.search(r"/blob/([a-f0-9]{40})/",r["link"])
            if not ref or not re.fullmatch(r"[\w.-]+/[\w.-]+",repo) or r["fork"] or not eligible(repo,r):
                log["scope"]+=1
                continue
            if r["blob"] in reg["blobs"] or sha(repo.lower().encode()) in reg["repos"]:
                log["prior"]+=1
                continue
            owner=repo.split("/")[0].lower()
            k=(owner in owners,repo,ref[1])
            hits[k].add((r["path"],r["blob"]))
            votes[k].add(page["query"])
    targets=[]
    picked=set()
    for k in sorted(hits,key=lambda k:(k[0],-len(votes[k]),-len(hits[k]),k[1:])):
        seen,repo,commit=k
        owner=repo.split("/")[0].lower()
        if owner in picked or len(picked)>=100:
            log["other_versions_or_cap"]+=1
            continue
        picked.add(owner)
        targets.append(dict(repo=repo,commit=commit,prior_owner=seen,votes=len(votes[k]),
                            hits=[dict(path=p,blob=b) for p,b in sorted(hits[k])]))
    return targets,dict(log)


def selection():
    return read_rows(BASE/"plan/files.jsonl.gz")


def run(out):
    exp182.verify()
    pages=read_rows(BASE/"index.jsonl.gz")
    if len(pages)!=len({(p["query"],p["page"]) for p in pages}):
        raise ValueError("duplicate page")
    targets,log=rank(pages)
    reg,_=registry()
    files=[]
    records=[]
    used=set()
    for t,tree in zip(targets,read_rows(BASE/"trees.jsonl.gz"),strict=True):
        if t!=tree["target"]:
            raise ValueError("incorrect tree")
        repo=t["repo"]
        hits={(f["path"],f["blob"]) for f in t["hits"]}
        dirs={PurePosixPath(p).parent for p,b in hits}
        def priority(f):
            p=f["path"]
            return ((p,f["blob"]) not in hits,not bool(exp139.ENTRY.search(p)),PurePosixPath(p).parent not in dirs,p)
        n=0
        skip=Counter()
        source=t["hits"] if tree["status"]=="unavailable" else tree["files"]
        for f in sorted(source,key=priority):
            p,b=f["path"],f["blob"]
            if not eligible(repo,f) or not 0<f.get("size",1)<=512000:
                skip["scope"]+=1
            elif b in used or b in reg["blobs"]:
                skip["duplicate"]+=1
            elif n>=24:
                skip["cap"]+=1
            else:
                used.add(b)
                files.append(dict(repo=repo,commit=t["commit"],blob=b,path=p,hit=(p,b) in hits))
                n+=1
        records.append(dict(repo=repo,accepted=n,prior_owner=t["prior_owner"],skipped=skip,
                            descriptors=tree.get("descriptors",[]),status=tree["status"]))
    if used&reg["blobs"] or any(sha(s["repo"].lower().encode()) in reg["repos"] for s in files):
        raise ValueError("old data")
    jsonl(out/"files.jsonl.gz",files)
    jsonl(out/"projects.jsonl",records)
    return dict(pages=len(pages),missing=38-len(pages),incomplete=sum(p["incomplete"] for p in pages),
                hits=sum(len(p["items"]) for p in pages),exclusions=log,files=len(files),targets=len(targets),
                repos=sum(r["accepted"]>0 for r in records),
                descriptors=sum(r["accepted"]>0 and bool(r["descriptors"]) for r in records),
                new_owners=sum(not r["prior_owner"] and r["accepted"]>0 for r in records),
                statuses=Counter(r["status"] for r in records))


if __name__=="__main__":
    command(run,__doc__)
