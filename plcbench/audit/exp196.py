"""Targeted regression only. Restore same-commit TwinCAT descriptors, enum declarations and GVLs."""
from collections import Counter
from pathlib import Path
import os
import sys
from ..core.data import ROOT
from ..networks.linked import resolve
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp167,exp169,exp177,exp187

BASE=ROOT/"evidence/196-bindings"


def collect(out):
    lookup=grouped(exp177.selection()+exp187.selection(),lambda r:r["repo"])
    first={r["repo"] for r in exp177.selection()}
    rows=[]
    ablations=[]
    for repo,extra in grouped(read_rows(BASE/"extra.jsonl"),lambda r:r["repo"]).items():
        selected=lookup[repo]
        assert len({r["commit"] for r in selected+extra})==1
        fs=exp167.files(selected,Path(os.environ["PLC_SEVENTH" if repo in first else "PLC_EIGHTH"]))
        add=exp167.files(extra,Path(os.environ["PLC_EXTRA"]))
        if len(fs)!=len(selected) or len(add)!=len(extra):
            raise ValueError("missing frozen source")
        for mode,settings in dict(full={},no_scope=dict(scoped=False),no_types=dict(types=False),
                                  no_time=dict(timing=False),base=dict(scoped=False,types=False,timing=False)).items():
            r=resolve(fs,add,**settings)
            if mode=="full":
                rows.append(dict(repo=repo,batch="posthoc",**r))
            ablations.append(dict(repo=repo,mode=mode,eligible=[t["unit"] for t in r["cases"]],
                             multi=sum(t["cohort"]=="blocks" for t in r["cases"]),
                             reasons=Counter(t["status"] for t in r["rejected"])))
    jsonl(out/"inventory.jsonl.gz",rows)
    jsonl(out/"ablation.jsonl",ablations)
    return {k:dict(cases=sum(len(r["eligible"]) for r in v),multi=sum(r["multi"] for r in v))
            for k,v in grouped(ablations,lambda r:r["mode"]).items()}


if __name__=="__main__":
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(collect,__doc__)
    else:
        command(lambda out:exp169.summarize(out,BASE,extended=True),__doc__)
