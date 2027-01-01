"""Regenerate all newly scheduled cases. Factor externally driveable ports separately from cadence."""
from collections import Counter
from ..core.data import ROOT
from ..caller import closed
from ..networks.chains import signature
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp244,exp249,exp260

BASE=ROOT/"evidence/261-drives"


def run(out):
    check_native(exp260.BASE/"result")
    models={t["id"]:t for src in (exp244.BASE,exp249.BASE) for t in exp244.cases(src)}
    cases=[]
    for row in read_rows(exp260.BASE/"result/callers.jsonl"):
        if "task" not in row:
            continue
        t=models[row["id"]]
        bindings=row.get("bindings",[])
        for mode,relax in (("timed",None),("closed",()),("allow_fixed",("fixed",)),
                           ("allow_toggle",("toggle",))):
            if mode!="timed" and not bindings:
                continue
            if mode=="timed":
                model=t["model"]
                inputs=t["inputs"]
            else:
                assert t["inputs"]==[r["port"] for r in bindings]
                model=closed(t["model"],bindings,relax)
                inputs=[r["port"] for r in bindings if r["kind"] in relax]
            cases.append(dict(t,origin=t["id"],id=signature([t["id"],mode]),model=model,mode=mode,inputs=inputs,
                              bindings=bindings,key=signature(model),task=[row["task"]]))
    jsonl(out/"cases.jsonl.gz",cases)
    return dict(models=len(cases),modes=Counter(t["mode"] for t in cases),
                periods=Counter(t["task"][0]["us"] for t in cases if t["mode"]=="timed"))


if __name__=="__main__":
    command(run,__doc__)
