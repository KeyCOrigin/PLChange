"""Bounded project sidecars at exactly the earlier revisions. All previous files stay in scope."""
from collections import Counter
from pathlib import Path
import os
import sys
from ..core.data import ROOT
from .common import command,grouped,read_rows,jsonl
from . import exp167,exp177,exp187,exp196
from .exp97 import check_native

BASE=ROOT/"evidence/203-manifests"


def plan(out):
    rows=exp177.selection()+exp187.selection()+read_rows(exp196.BASE/"extra.jsonl")
    original={(r["repo"],r["path"]):dict((k,r[k]) for k in ("repo","path","commit","blob")) for r in rows}
    trees=read_rows(BASE/"trees.jsonl.gz")
    for t in trees:
        assert {r["commit"] for r in rows if r["repo"]==t["repo"]}=={t["commit"]}
        for r in t["files"]:
            if 0<r["size"]<=512000:
                key=t["repo"],r["path"]
                if key in original:
                    assert r["blob"]==original[key]["blob"]
                original[key]=dict(repo=t["repo"],commit=t["commit"],path=r["path"],blob=r["blob"])
    jsonl(out/"selected.jsonl.gz",original.values())
    return dict(trees=Counter(t["status"] for t in trees),files=len(original),
                formats=Counter(Path(p).suffix.lower() for _,p in original))


def selected(base=BASE):
    check_native(base/"plan")
    return read_rows(base/"plan/selected.jsonl.gz")


def sources(base=BASE):
    return Path(os.environ["PLC_202" if base==BASE else "PLC_NEW202"])


def projects(base=BASE):
    for repo,group in grouped(selected(base),lambda r:r["repo"]).items():
        fs=exp167.files(group,sources(base))
        yield repo,fs,sorted(set(r["path"] for r in group)-fs.keys())


def availability(out,base=BASE):
    rows=[dict(repo=repo,n=len(fs),missing=missing) for repo,fs,missing in projects(base)]
    jsonl(out/"availability.jsonl",rows)
    return dict(repos=len(rows),files=sum(r["n"] for r in rows),missing=sum(len(r["missing"]) for r in rows))


if __name__=="__main__":
    if "--plan" in sys.argv:
        sys.argv.remove("--plan")
        command(plan,__doc__)
    else:
        command(availability,__doc__)
