"""Audit control syntax on historical timer-bearing units before symbolic projection."""
from collections import Counter
import sys

from ..core.data import ROOT
from ..networks.callgraph import Project
from ..networks.flow import Reader,TIMED,declarations
from .common import command,read_rows,jsonl
from .exp167 import old
from .exp97 import check_native

BASE=ROOT/"evidence/168-syntax"


def walk(nodes):
    for t in nodes:
        yield t
        if t.op in ("if","case"):
            for _,body in t.arms:
                yield from walk(body)
            yield from walk(t.otherwise)


def extract(out):
    rows=[]
    for batch,repo,fs in old():
        for u in Project(fs).all():
            if not any(t["type"] in TIMED for t in u.calls):
                continue
            row=dict(repo=repo,batch=batch,file=u.file,unit=u.name)
            try:
                decl,_=declarations(u)
                statements=list(walk(Reader(u).parse()))
                uses=Counter(t.key for t in statements if t.op=="call" and
                             decl.get(t.key,{}).get("type","").split(".")[-1] in TIMED)
                row.update(status="structured",ops=dict(Counter(t.op for t in statements)),calls=dict(uses))
            except ValueError as e:
                row.update(status=str(e))
            rows.append(row)
    jsonl(out/"syntax.jsonl.gz",rows)
    return dict(units=len(rows))


def run(out):
    check_native(BASE/"source")
    rows=read_rows(BASE/"source/syntax.jsonl.gz")
    bad=[r for r in rows if r["status"]!="structured"]
    jsonl(out/"failures.jsonl",bad)
    return dict(status=dict(Counter(r["status"] for r in rows)),
                cases=sum("case" in r.get("ops",{}) for r in rows),
                repeated=sum(max(r.get("calls",{}).values(),default=0)>1 for r in rows))


if __name__=="__main__":
    source="--source" in sys.argv
    if source:
        sys.argv.remove("--source")
    command(extract if source else run,__doc__)
