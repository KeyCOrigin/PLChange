"""Repository-only sampling with a locked historical registry and separate acquisition step."""
from collections import Counter
from pathlib import PurePosixPath
import re
import sys
from ..core.data import ROOT,sha
from .common import command,read_rows,jsonl
from . import exp139,exp182,exp187,exp203,exp217

BASE=ROOT/"evidence/218-holdout"
QUERIES=[("twincat "+s,"",1) for s in ("machine","conveyor","control","automation","pump","production","packaging","sorting")]
QUERIES+=[(q,s,i) for q in ("twincat","beckhoff plc") for s in ("updated","stars") for i in (1,2,3)]


def registry():
    reg,owners=exp187.registry()
    for p in read_rows(exp187.BASE/"index.jsonl.gz"):
        for r in p["items"]:
            owners.add(r["repo"].split("/")[0].lower())
            reg["repos"].add(sha(r["repo"].lower().encode()))
            reg["blobs"].add(r["blob"])
    for folder in (exp187.BASE,exp203.BASE):
        for t in read_rows(folder/"trees.jsonl.gz"):
            reg["blobs"].update(f["blob"] for f in t["files"])
    reg["blobs"].update(r["blob"] for r in exp203.selected())
    return reg,owners


def rank(pages):
    reg,owners=registry()
    targets={}
    for page in pages:
        assert tuple(page["query"]) in QUERIES
        for t in page["items"]:
            name=t["repo"].lower()
            owner=name.split("/")[0]
            if (owner in owners or sha(name.encode()) in reg["repos"] or t["fork"] or t["archived"]
                    or not 4<=t["size"]<=100000 or exp139.EXCLUDE.search(name) or exp182.SKIP.search(name)
                    or not re.fullmatch(r"[\w.-]+/[\w.-]+",name)
                    or not re.fullmatch(r"[\w./-]+",t["branch"]) or ".." in t["branch"]
                    or re.search("course|exercise|homework|tutorial|learning|simulator|driver|assistant|interpreter",name)):
                continue
            targets.setdefault(owner,dict(repo=t["repo"],branch=t["branch"]))
    return list(targets.values())[:240]


def priority(f):
    p=f["path"].lower()
    suffix=PurePosixPath(p).suffix
    return (0 if suffix in (".plcproj",".tctto") else
            1 if re.search(r"main|prg|state|timer|delay|sequ|conveyor|motor|pump|alarm|valve|process",p.split("/")[-1]) else
            2 if suffix in (".tcgvl",".tcdut") else 3,p)


def plan(out):
    exp217.verify()
    pages=read_rows(BASE/"index.jsonl.gz")
    targets=rank(pages)
    trees=read_rows(BASE/"trees.jsonl.gz")
    selected=[]
    audit=[]
    reg,_=registry()
    used=set()
    for t,tree in zip(targets,trees,strict=True):
        if any(tree[k]!=v for k,v in t.items()):
            raise ValueError("tree order")
        files=[f for f in tree["files"] if 0<f["size"]<=512000 and not f["path"].startswith("/")
               and ".." not in f["path"].split("/") and re.fullmatch("[a-f0-9]{40}",f["blob"])
               and not exp139.EXCLUDE.search(f["path"]) and not exp182.SKIP.search(f["path"])]
        def count(suffix):
            return sum(f["path"].lower().endswith(suffix) for f in files)
        ids={r["blob"] for r in files}
        reason=tree["status"]
        if reason=="ok":
            if not (count(".plcproj") and count(".tctto") and count(".tcpou")>=2):
                reason="scope"
            elif ids&reg["blobs"]:
                reason="prior_object"
            elif ids&used:
                reason="shared_object"
            elif len(selected)>=3000:
                reason="cap"
            else:
                used.update(ids)
                for f in sorted(files,key=priority)[:72]:
                    selected.append(dict(f,repo=t["repo"],commit=tree["commit"]))
        audit.append(dict(t,status=reason,n=len(files),capped=len(files)>72))
    jsonl(out/"selection.jsonl",audit)
    jsonl(out/"selected.jsonl.gz",selected)
    return dict(pages=len(pages),ranked=len(targets),statuses=Counter(t["status"] for t in audit),
                repos=len({r["repo"] for r in selected}),files=len(selected),
                capped=sum(t["status"]=="ok" and t["capped"] for t in audit))


if __name__=="__main__":
    exp217.verify()
    if "--plan" in sys.argv:
        sys.argv.remove("--plan")
        command(plan,__doc__)
    else:
        command(lambda out:exp203.availability(out,BASE),__doc__)
