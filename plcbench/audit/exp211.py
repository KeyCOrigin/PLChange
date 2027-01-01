"""Three-way offline strategy prediction using only pre-solve features. Rotate each label three ways."""
import argparse
import sys
from ..core.data import ROOT,sha
from ..verification.screen import inspect
from ..probes.local import MODELS
from ..probes.hypothesis_score import load_scores
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp193

BASE=ROOT/"evidence/211-forecast"
SYSTEM="Choose the cheapest worst-case PLC diagnostic policy. Reply only with its digit (0, 1 or 2)."
FIELDS=("012",)
NAMES=["fixed","feedback","observe"]


def plan(out):
    prompts={}
    index=[]
    for meta,bank in exp193.panels():
        if meta["phase"]!="stable":
            continue
        f=inspect(bank,4)
        g=[inspect({k:[j,[v[i]]] for k,(j,v) in bank.items()},4) for i in (0,1)]
        for fee in (20,5000):
            lines=["Locate one reset among four stages. Delay is either zero or a fixed unknown offset.",
                   "Tests cost 1000 + ms + 20 per internal bit. Each report may have one bit error.",
                   "Fixed precommits all tests. Feedback adapts after each report.",
                   f"Observe first pays {fee} once to know delay exactly, then uses either policy.",
                   "Tie order fixed, feedback, observe. No solver fee in this comparison.",
                   f"Period {meta['dt']} ms. Delay {meta['delta']} scans. Memory {meta['hold']} scans.",
                   f"Hidden delay: {f['patterns']} separation patterns, estimated adaptive saving {f['gap']}.",
                   "After reveal, patterns and estimated adaptive saving in each phase: "+
                   str([(v["patterns"],v["gap"]) for v in g])]
            keys=[]
            for k in range(3):
                text="\n".join(lines+[f"{j} {n}" for j,n in enumerate(NAMES[k:]+NAMES[:k])])
                key=sha(text.encode())
                prompts[key]=text
                keys.append(key)
            index.append(dict(meta=meta,fee=fee,keys=keys))
    jsonl(out/"prompts.jsonl.gz",(dict(key=k,text=v) for k,v in sorted(prompts.items())))
    jsonl(out/"index.jsonl.gz",index)
    return dict(tasks=len(index),prompts=len(prompts),system=SYSTEM)


def forecasts(out):
    check_native(BASE/"plan")
    rows=[]
    for m in MODELS:
        scores=load_scores(BASE,m,SYSTEM,FIELDS)
        for t in read_rows(BASE/"plan/index.jsonl.gz"):
            predictions=[NAMES[(int(scores[key][0])+i)%3] for i,key in enumerate(t["keys"])]
            rows.append(dict(t,model=m,predictions=predictions,stable=len(set(predictions))==1))
    jsonl(out/"forecasts.jsonl.gz",rows)
    return {k:dict(n=len(v),stable=sum(t["stable"] for t in v)) for k,v in grouped(rows,lambda r:r["model"]).items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument("--generate",choices=MODELS)
    parser.add_argument("--plan",action="store_true")
    args,sys.argv[1:]=parser.parse_known_args()
    if args.generate:
        from ..probes.propose_local import inference
        inference(BASE/args.generate,args.generate,"mps",BASE,FIELDS,SYSTEM)
    else:
        command(plan if args.plan else forecasts,__doc__)
