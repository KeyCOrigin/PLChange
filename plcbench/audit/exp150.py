"""Independent supplement from frozen metadata. Never read project bodies during selection."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import re
import sys

from ..core.data import ROOT,sha
from .common import command,read_rows,jsonl
from .exp139 import registered,valid,BASE as BEFORE

BASE=ROOT/"evidence/150-supplement"


def selection():
    return read_rows(BASE/"plan/selected.jsonl.gz")


def run(out):
    pages=read_rows(BASE/"index.jsonl.gz")
    if len(pages)!=len({(p["query"],p["page"]) for p in pages}):
        raise ValueError("Repeated index page")
    reg,owners=registered()
    for p in read_rows(BEFORE/"index.jsonl.gz"):
        for r in p["items"]:
            reg["repos"].add(sha(r["repo"].lower().encode()))
            owners.add(r["repo"].split("/")[0].lower())
            reg["blobs"].add(r["blob"])
    for p in read_rows(BEFORE/"trees.jsonl.gz"):
        reg["blobs"].update(t["blob"] for t in p["files"])
    counts=Counter()
    hits=defaultdict(set)
    for p in pages:
        for r in p["items"]:
            repo,path,blob=r["repo"],r["path"],r["blob"]
            ref=re.search(r"/blob/([a-f0-9]{40})/",r["link"])
            if (not ref or r["fork"] or not re.fullmatch(r"[\w.-]+/[\w.-]+",repo)
                    or not valid(repo+"/"+path,blob)):
                counts["scope"]+=1
            elif sha(repo.lower().encode()) in reg["repos"] or blob in reg["blobs"]:
                counts["prior"]+=1
            else:
                hits[repo,ref[1],path,blob].add(p["query"])
    projects={}
    used=set()
    selected=[]
    for (repo,commit,path,blob),queries in sorted(hits.items(),key=lambda a:(-len(a[1]),a[0])):
        if (repo not in projects and len(projects)>=180 or blob in used
                or repo in projects and (projects[repo][0]!=commit or projects[repo][1]>=5)):
            counts["duplicate_or_cap"]+=1
            continue
        used.add(blob)
        projects.setdefault(repo,[commit,0])[1]+=1
        selected.append(dict(repo=repo,commit=commit,path=path,blob=blob,votes=len(queries),
                             prior_owner=repo.split("/")[0].lower() in owners))
    jsonl(out/"selected.jsonl.gz",selected)
    return dict(pages=len(pages),missing=33-len(pages),incomplete=sum(p["incomplete"] for p in pages),
                hits=sum(len(p["items"]) for p in pages),reasons=dict(counts),files=len(selected),
                repos=len(projects),unseen_owners=len({r["repo"].split("/")[0].lower()
                    for r in selected if not r["prior_owner"]}))


if __name__=="__main__":
    if sys.argv[1]=="--import":
        BASE.mkdir(parents=True,exist_ok=True)
        dest=BASE/"index.jsonl.gz"
        if dest.exists():
            raise ValueError("Index already locked")
        jsonl(dest,[json.loads(p.read_text()) for p in sorted(Path(sys.argv[2]).glob("*.json"))])
    else:
        command(run,__doc__)
