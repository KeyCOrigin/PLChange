"""Revision pairs and single-version prompt fingerprints. Bodies and prompts stay in the local cache."""
from collections import Counter
from pathlib import Path
import os
from xml.etree.ElementTree import ParseError
from ..core.data import ROOT,sha
from ..networks.intake import git_id
from ..correction import sections,windows,question
from .common import command,jsonl,read_rows,digest
from . import exp240,exp241
from .exp97 import check_native

BASE=ROOT/"evidence/242-repairs"
VERSIONS=("before","after")


def pair(r):
    data=[(Path(os.environ["PLC239_PAIRS"])/r[k]).read_bytes() for k in VERSIONS]
    if [git_id(b) for b in data]!=[r[k] for k in VERSIONS]:
        raise ValueError("corrupt")
    return data


def inspect(data):
    full=[sections(b) for b in data]
    body,views=windows(*full)
    return body,views,full


def run(out):
    exp241.verify()
    check_native(exp240.BASE/"result")
    labels={}
    for line in (BASE/"review.tsv").read_text().splitlines():
        i,category,note=line.split("\t")
        assert int(i) not in labels
        labels[int(i)]=(category,note)
    rows=[]
    exclusions=[]
    prompts={}
    for i,r in enumerate(read_rows(exp240.BASE/"result/candidates.jsonl")):
        data=pair(r)
        try:
            body,views,full=inspect(data)
        except (ValueError,ParseError) as exc:
            if i in labels:
                raise
            reason="invalid_xml" if isinstance(exc,ParseError) else str(exc)
        else:
            if i in labels:
                cat,note=labels.pop(i)
                versions={}
                for k,raw,(view,lines) in zip(VERSIONS,data,views,strict=True):
                    keys=[]
                    for rev in (False,True):
                        text=question(view,rev)
                        key=sha(text.encode())
                        prompts[key]=text
                        keys.append(key)
                    versions[k]=dict(sha256=sha(raw),lines=lines,span=[view[0][0],view[-1][0]],keys=keys)
                rows.append(dict(r,id=i,category=cat,target=note,section=body,versions=versions,
                                 url="https://github.com/"+r["repo"]+"/commit/"+r["commit"]))
                continue
            if i in (3,4,18,19,39,84,90):
                reason="build_or_syntax"
            elif i in (1,2,9,12,22,26,45,51,71,96,97):
                reason="feature_or_mixed"
            else:
                reason="ambiguous"
        exclusions.append(dict(id=i,commit=r["commit"],reason=reason))
    assert not labels and len(rows)+len(exclusions)==100
    folder=Path(os.environ["PLC239"])/"model/plan"
    folder.mkdir(exist_ok=True,parents=True)
    path=folder/"prompts.jsonl.gz"
    jsonl(path,[dict(key=k,text=v) for k,v in sorted(prompts.items())])
    jsonl(out/"pairs.jsonl",rows)
    jsonl(out/"excluded.jsonl",exclusions)
    return dict(pairs=len(rows),repos=len({r["repo"] for r in rows}),
                files=len({(r["repo"],r["path"]) for r in rows}),owners=len({r["repo"].split("/")[0] for r in rows}),
                unique_blobs=len({r[k] for r in rows for k in VERSIONS}),
                categories=Counter(r["category"] for r in rows),excluded=Counter(r["reason"] for r in exclusions),
                prompts=len(prompts),source=digest(path),cohort="historical")


if __name__=="__main__":
    command(run,__doc__)
