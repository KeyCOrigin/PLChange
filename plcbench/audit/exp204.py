"""Measure project isolation, task references and structured field availability before slicing."""
from collections import Counter
from ..networks.catalog import build,scopes
from .common import command,jsonl
from . import exp203


def run(out):
    rows=[]
    for repo,fs,_ in exp203.projects():
        for path,files,missing in scopes(fs):
            p,meta=build(files)
            roots=[k for t in meta["tasks"] for k in t["roots"]]
            rows.append(dict(repo=repo,path=path,missing=missing,n=len(files),**meta,
                             globals=sum(u.kind=="global" for u in p.all()),
                             unresolved=[k for k in roots if len(p.defs.get(k,[]))!=1]))
    jsonl(out/"projects.jsonl.gz",rows)
    jsonl(out/"incomplete.jsonl",(r for r in rows if r["unresolved"] or r["missing"] or r["issues"]))
    return dict(scopes=len(rows),manifests=sum(bool(r["path"]) for r in rows),
                complete_members=sum(not r["missing"] for r in rows),tasks=sum(len(r["tasks"]) for r in rows),
                explicit_us=sum(bool(t["us"]) for r in rows for t in r["tasks"]),
                unresolved=sum(len(r["unresolved"]) for r in rows),types=Counter(k for r in rows for k in r["types"].values()),
                **{k:sum(r[k] for r in rows) for k in ("members","globals","time_bindings")})


if __name__=="__main__":
    command(run,__doc__)
