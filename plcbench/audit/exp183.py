"""Post-hoc initial state intervention on the inactive first-cohort programs. Never grant a port."""
from copy import deepcopy
import sys

from ..core.data import ROOT,write
from ..networks.native import build_networks
from ..networks.timeline import run,channel
from ..networks.trials import actions
from ..verification.retest import clocks
from ..verification.routing import verify,solve
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp178,exp182

BASE=ROOT/"evidence/183-initial"


def variants():
    check_native(exp182.BASE/"result")
    inactive={r["id"] for r in read_rows(exp182.BASE/"result/cases.jsonl") if r["inactive"]}
    for t in exp169.tasks(exp178.BASE):
        if t["id"] not in inactive:
            continue
        m=t["model"]
        assert not m["ports"]
        for i in [None]+[j for j,ty in enumerate(m["types"]) if ty=="bool" and j!=m["register"]]:
            alt=deepcopy(m)
            if i is not None:
                alt["first"][i]^=1
            yield t["unit"]+"."+("declared" if i is None else t["fields"][i]),alt


def capture(out):
    nets=dict(variants())
    rows=[]
    with build_networks(nets,flow=True) as (execute,build):
        for key,m in nets.items():
            for j in actions(m):
                for c,ts in enumerate(clocks(j["times"])):
                    paths=[execute(key,j["signals"],ts,j["cut"],mask) for mask in (0,1,2)]
                    rows.append(dict(key=key,job=j,clock=c,paths=paths))
    write(out/"build.json",build)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(variants=len(nets),paths=len(rows)*3)


def audit(out):
    check_native(BASE/"capture")
    nets=dict(variants())
    rows=read_rows(BASE/"capture/paths.jsonl.gz")
    scores=[]
    errors=[]
    proofs=[]
    for key,values in grouped(rows,lambda r:r["key"]).items():
        bits=0
        for r in values:
            j=r["job"]
            t=list(clocks(j["times"]))[r["clock"]]
            for i,x in enumerate(r["paths"]):
                y=run(nets[key],dict(j,times=t),i-1 if i else None)
                if x!=y:
                    errors.append(dict(r,reset=i-1,expected=y))
                if i==0:
                    for v in x:
                        bits|=(v&15)|((v>>4)&15)
        score=dict(key=key,activated=bool(bits),bits=bits)
        for view,shift in (("end",0),("event",4)):
            b={}
            for r in values:
                j=r["job"]
                b.setdefault(j["probe"],(j,[[]]))[1][0].append([channel(p,shift) for p in r["paths"]])
            ref=solve(b,2,["fixed","feedback"])
            verify(b,2,ref)
            score[view]=ref["fixed"].get("price")
            proofs.append(dict(key=key,view=view,ref=ref))
        scores.append(score)
    jsonl(out/"interventions.jsonl",scores)
    jsonl(out/"proofs.jsonl.gz",proofs)
    jsonl(out/"mismatches.jsonl",errors)
    jsonl(out/"failures.jsonl",(s for s in scores if not s["end"] and not s["event"]))
    return dict(mismatches=len(errors),changed=[s["key"] for s in scores if s["activated"]],
                distinguishable=[s["key"] for s in scores if s["end"] or s["event"]])


if __name__=="__main__":
    native="--native" in sys.argv
    if native:
        sys.argv.remove("--native")
    command(capture if native else audit,__doc__)
