"""Retrospective sidecar and method discovery on the frozen six. Never change blind scores."""
from collections import Counter
from pathlib import Path
import os
from ..core.data import ROOT
from ..external import Controls,methods
from . import exp167,exp169,exp203,exp218,exp219
from .common import command,read_rows,jsonl,grouped

BASE=ROOT/"evidence/229-external"


def run(out):
    rows=[]
    extras=grouped(read_rows(BASE/"hmi.jsonl"),lambda t:t["repo"])
    tasks=grouped(exp169.tasks(exp219.BASE),lambda t:t["repo"])
    counters=Counter()
    commits={r["repo"]:r["commit"] for r in exp203.selected(exp218.BASE)}
    for repo,fs,_ in exp203.projects(exp218.BASE):
        if repo not in tasks:
            continue
        context=[]
        for r in extras.get(repo,[]):
            assert r["commit"]==commits[repo]
            raw=exp167.files([r],Path(os.environ["PLC_PATCH"]))[r["path"]]
            counters["files"]+=1
            if not r["path"].lower().endswith((".content",".view")):
                counters["unsupported"]+=1
                continue
            p=Controls()
            p.feed(raw.decode("utf-8-sig"))
            p.close()
            counters["errors"]+=p.errors
            context.extend(dict(t,file=r["path"]) for t in p.actions)
        for t in tasks[repo]:
            side=[a for a in context if a["field"] in t["fields"]]
            found=list(methods(fs[t["file"]],t["fields"]))
            rows.append(dict(repo=repo,id=t["id"],unit=t["unit"],file=t["file"],fields=t["fields"],
                             methods=found,events=side,actions=[a for a in side+found if a["kind"]!="method_effect"]))
    jsonl(out/"linked.jsonl",rows)
    jsonl(out/"unmodeled.jsonl",(r for r in rows if any(t["kind"]=="method_effect" for t in r["methods"])))
    return dict(counters,tasks=len(rows),matched=sum(bool(t["actions"]) for t in rows),
                evidence=Counter(a["kind"] for r in rows for a in r["events"]+r["methods"]))


if __name__=="__main__":
    command(run,__doc__)
