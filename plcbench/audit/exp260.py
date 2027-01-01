"""After the blind score, look up the actual scheduled caller of each detached timing component."""
from collections import Counter
from ..core.data import ROOT
from ..networks.catalog import scopes,build,ERRORS
from ..caller import direct,drives
from .common import command,jsonl,read_rows,grouped
from . import exp203,exp218,exp244,exp248,exp249

BASE=ROOT/"evidence/260-callers"


def trace(files,t):
    if t["task"]:
        return dict(status="task_root")
    if not t["complete"]:
        return dict(status="incomplete")
    meta={}
    try:
        fs,=[f for name,f,missing in scopes(files) if name==t["project"] and not missing]
        p,catalog=build(fs)
        root,seq,call,task=direct(p,catalog,t)
        meta=dict(task=task,caller=root.name,file=root.file,line=call.line,instance=call.key)
        bindings=drives(p,root,seq,call,t["inputs"])
        return dict(meta,status="bound",bindings=bindings)
    except ERRORS as exc:
        return dict(meta,status=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)


def run(out):
    results=[]
    for batch,base,groups in (("historical",exp244.BASE,[exp203.projects(),exp203.projects(exp218.BASE)]),
                              ("transfer_replay",exp249.BASE,[exp248.projects()])):
        models=grouped(exp244.cases(base),lambda t:t["repo"])
        expected={s["repo"]:s for s in read_rows(base/"source/sources.jsonl.gz")}
        for group in groups:
            for repo,files,missing in group:
                if repo not in models:
                    continue
                if set(expected[repo]["files"])!=files.keys():
                    raise ValueError("file membership changed")
                for t in models.pop(repo):
                    result=trace(files,t)
                    results.append(dict(result,batch=batch,id=t["id"],repo=repo,unit=t["unit"]))
        assert not models
    jsonl(out/"callers.jsonl",results)
    jsonl(out/"unbound.jsonl",[t for t in results if t["status"] not in ("task_root","bound")])
    return {k:dict(cases=len(v),new_periods=sum("task" in t for t in v),counts=Counter(t["status"] for t in v))
            for k,v in grouped(results,lambda r:r["batch"]).items()}


if __name__=="__main__":
    command(run,__doc__)
