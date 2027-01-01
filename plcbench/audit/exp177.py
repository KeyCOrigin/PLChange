"""Seventh split from immutable public metadata and trees, before reading program text."""
from collections import Counter,defaultdict
from pathlib import PurePosixPath
import re
from ..core.data import ROOT,sha
from .common import command,jsonl,read_rows
from . import exp139,exp150,exp173

BASE=ROOT/"evidence/177-intake"
SUFFIX=exp139.SUFFIX+(".iecst",".exp")


def registry():
    reg,owners=exp139.registered()
    for folder in (exp139.BASE,exp150.BASE):
        for page in read_rows(folder/"index.jsonl.gz"):
            for r in page["items"]:
                reg["repos"].add(sha(r["repo"].lower().encode()))
                reg["blobs"].add(r["blob"])
                owners.add(r["repo"].split("/")[0].lower())
    for tree in read_rows(exp139.BASE/"trees.jsonl.gz"):
        reg["blobs"].update(f["blob"] for f in tree["files"])
    return reg,owners


def valid(path,blob):
    return (path.lower().endswith(SUFFIX) and not path.startswith("/") and ".." not in path.split("/")
            and bool(re.fullmatch(r"[a-f0-9]{40}",blob))
            and not (exp139.SKIP.search(path) or exp139.EXCLUDE.search(path)))


def rank(pages):
    reg,owners=registry()
    hits=defaultdict(set)
    votes=defaultdict(set)
    stats=Counter()
    for page in pages:
        for r in page["items"]:
            repo,path,blob=r["repo"],r["path"],r["blob"]
            ref=re.search(r"/blob/([a-f0-9]{40})/",r["link"])
            if (not ref or not re.fullmatch(r"[\w.-]+/[\w.-]+",repo) or r["fork"]
                    or not valid(path,blob) or exp139.EXCLUDE.search(repo+"/")):
                stats["scope"]+=1
            elif blob in reg["blobs"] or sha(repo.lower().encode()) in reg["repos"]:
                stats["prior"]+=1
            else:
                hits[repo,ref[1]].add((path,blob))
                votes[repo,ref[1]].add(page["query"])
    used=set()
    result=[]
    def owner(pair):
        return pair[0].split("/")[0].lower()
    for key in sorted(hits,key=lambda k:(owner(k) in owners,-len(votes[k]),-len(hits[k]),k)):
        if len(result)>=100 or owner(key) in used:
            stats["skipped_project_versions"]+=1
            continue
        used.add(owner(key))
        result.append(dict(repo=key[0],commit=key[1],hits=[dict(path=p,blob=b) for p,b in sorted(hits[key])],
                           votes=len(votes[key]),prior_owner=owner(key) in owners))
    return result,dict(stats)


def selection():
    return read_rows(BASE/"plan/files.jsonl.gz")


def run(out):
    exp173.verify()
    pages=read_rows(BASE/"index.jsonl.gz")
    if len({(p["query"],p["page"]) for p in pages})!=len(pages):
        raise ValueError("duplicate page")
    trees=read_rows(BASE/"trees.jsonl.gz")
    targets,stats=rank(pages)
    reg,_=registry()
    selected=[]
    records=[]
    used=set()
    for t,tree in zip(targets,trees,strict=True):
        if tree["target"]!=t:
            raise ValueError("changed tree")
        want={(x["path"],x["blob"]) for x in t["hits"]}
        folders={PurePosixPath(p).parent for p,_ in want}
        def priority(f):
            p=f["path"]
            return ((p,f["blob"]) not in want,not bool(exp139.ENTRY.search(p)),
                    PurePosixPath(p).parent not in folders,p)
        files=tree["files"] if tree["status"]!="unavailable" else t["hits"]
        n=0
        reasons=Counter()
        for f in sorted(files,key=priority):
            p,b=f["path"],f["blob"]
            if not valid(p,b) or not 0<f.get("size",1)<=512000:
                reasons["scope"]+=1
            elif b in used or b in reg["blobs"]:
                reasons["duplicate"]+=1
            elif n>=24:
                reasons["cap"]+=1
            else:
                used.add(b)
                selected.append(dict(repo=t["repo"],commit=t["commit"],path=p,blob=b,
                                     hit=(p,b) in want,prior_owner=t["prior_owner"]))
                n+=1
        records.append(dict(repo=t["repo"],status=tree["status"],accepted=n,skipped=dict(reasons)))
    if used&reg["blobs"] or any(sha(s["repo"].lower().encode()) in reg["repos"] for s in selected):
        raise ValueError("split leakage")
    jsonl(out/"files.jsonl.gz",selected)
    jsonl(out/"projects.jsonl",records)
    return dict(pages=len(pages),missing=51-len(pages),incomplete=sum(p["incomplete"] for p in pages),
                hits=sum(len(p["items"]) for p in pages),exclusions=stats,prior={k:len(v) for k,v in reg.items()},
                trees=dict(Counter(r["status"] for r in records)),files=len(selected),targets=len(targets),
                repos=len({r["repo"] for r in selected}),new_owners=len({r["repo"] for r in selected if not r["prior_owner"]}),
                suffixes=dict(Counter(PurePosixPath(r["path"]).suffix.lower() for r in selected)))


if __name__=="__main__":
    command(run,__doc__)
