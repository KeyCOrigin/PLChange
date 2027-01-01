"""Rerun all old repositories without supplementing their manifests. Hold file sets constant."""
from collections import Counter
import sys
from ..core.data import ROOT,sha
from ..retention import extract,select
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from . import exp203,exp218,exp239

BASE=ROOT/"evidence/244-expanded"


def collect(out,projects,ablate=True):
    models=[]
    rejected=[]
    manifest=[]
    modes=["full"]+(["syntax","shadows","aliases","parallel"] if ablate else [])
    for repo,fs,missing in projects:
        manifest.append(dict(repo=repo,missing=missing,files={k:sha(v) for k,v in fs.items()}))
        for mode in modes:
            opts={mode:False} if mode!="full" else {}
            for r in extract(fs,**opts):
                row=dict(r,repo=repo,mode=mode)
                if r["status"]=="eligible":
                    models.append(row)
                else:
                    rejected.append(row)
    jsonl(out/"sources.jsonl.gz",manifest)
    jsonl(out/"candidates.jsonl.gz",models)
    jsonl(out/"rejections.jsonl.gz",rejected)
    return dict(repos=len(manifest),modes=modes,missing=sum(len(r["missing"]) for r in manifest),
                eligible=Counter(r["cohort"] for r in models if r["mode"]=="full" and not r["environment"]),
                failures=Counter(r["status"] for r in rejected if r["mode"]=="full"))


def cases(base=BASE):
    check_native(base/"result")
    return read_rows(base/"result/cases.jsonl.gz")


def report(out,base=BASE,prior=()):
    check_native(base/"source")
    models=read_rows(base/"source/candidates.jsonl.gz")
    details=[]
    results={}
    for mode,group in grouped(models,lambda t:t["mode"]).items():
        items=list(select(group,prior))
        details.extend(items)
        kept=[t for t in items if t["selection"]=="selected"]
        strict=[t for t in kept if t["cohort"]!="parallel"]
        results[mode]=dict(selected=len(kept),repos=len({t["repo"] for t in kept}),linked=len(strict),
                           linked_repos=len({t["repo"] for t in strict}),groups=Counter(t["cohort"] for t in kept),
                           pins=sum(bool(t["pins"]) for t in kept),complete=sum(t["complete"] for t in kept),
                           no_ports=sum(not t["inputs"] for t in kept),excluded=Counter(t["selection"] for t in items))
    jsonl(out/"decisions.jsonl.gz",({k:t[k] for k in ("repo","mode","key","selection","unit")} for t in details))
    tasks=[t for t in details if t["mode"]=="full" and t["selection"]=="selected"]
    jsonl(out/"cases.jsonl.gz",tasks)
    repos={t["repo"] for t in tasks}
    jsonl(out/"misses.jsonl",(dict(repo=t["repo"],missing=t["missing"])
          for t in read_rows(base/"source/sources.jsonl.gz") if t["repo"] not in repos))
    if base==BASE:
        old={k for r in read_rows(exp239.BASE/"result/historical.jsonl") for k in r["keys"]}
        current={t["key"] for t in tasks if t["cohort"]!="parallel"}
        results["matched"]=dict(old=len(old),retained=len(old&current),new=len(current-old),lost=len(old-current))
        jsonl(out/"lost.jsonl",[dict(key=k) for k in sorted(old-current)])
    return results


if __name__=="__main__":
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:collect(out,(t for b in (exp203.BASE,exp218.BASE) for t in exp203.projects(b))),__doc__)
    else:
        command(report,__doc__)
