"""Select projects solely from metadata, excluding historical owners, sources and duplicates."""
from collections import Counter
import os
from pathlib import Path
import re
from ..core.data import ROOT,sha
from .common import command,jsonl,read_rows,grouped
from . import exp139,exp167,exp182,exp218,exp240,exp247
from .exp97 import check_native

BASE=ROOT/"evidence/248-transfer"
QUERIES=[("twincat",s,i) for i in range(4,11) for s in ("updated","stars")]
QUERIES+=[(q,"",i) for i in range(1,5) for q in ("twincat3","beckhoff plc","twincat plc in:readme")]


def registry():
    reg,owners=exp218.registry()
    def seen(r):
        owners.add(r["repo"].split("/")[0].lower())
        reg["repos"].add(sha(r["repo"].lower().encode()))
    for page in read_rows(exp218.BASE/"index.jsonl.gz"):
        for r in page["items"]:
            seen(r)
    for r in read_rows(exp240.BASE/"heads.jsonl"):
        seen(r)
    for t in read_rows(exp218.BASE/"trees.jsonl.gz"):
        seen(t)
        reg["blobs"].update(f["blob"] for f in t["files"])
    for t in read_rows(exp240.BASE/"history.jsonl.gz"):
        reg["blobs"].update(f[k] for f in t["files"] for k in ("before","after"))
    return reg,owners


def rank(pages):
    reg,owners=registry()
    targets={}
    if [tuple(p["query"]) for p in pages]!=QUERIES:
        raise ValueError("unexpected query list")
    for page in pages:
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
    return list(targets.values())[:360]


def plan(out):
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
            elif len(selected)>=3800:
                reason="cap"
            else:
                used.update(ids)
                assert re.fullmatch("[a-f0-9]{40}",tree["commit"])
                for f in sorted(files,key=exp218.priority)[:96]:
                    selected.append(dict(f,repo=t["repo"],commit=tree["commit"]))
        audit.append(dict(t,status=reason,n=len(files),capped=len(files)>96))
    jsonl(out/"selection.jsonl",audit)
    jsonl(out/"selected.jsonl.gz",selected)
    return dict(pages=len(pages),query_errors=sum(bool(p.get("error")) for p in pages),ranked=len(targets),
                statuses=Counter(t["status"] for t in audit),repos=len({r["repo"] for r in selected}),
                files=len(selected),capped=sum(t["status"]=="ok" and t["capped"] for t in audit))


def projects():
    exp247.verify()
    check_native(BASE/"plan")
    for repo,rows in grouped(read_rows(BASE/"plan/selected.jsonl.gz"),lambda r:r["repo"]).items():
        files=exp167.files(rows,Path(os.environ["PLC239_NEW"]))
        yield repo,files,sorted(set(r["path"] for r in rows)-files.keys())


if __name__=="__main__":
    exp247.verify()
    command(plan,__doc__)
