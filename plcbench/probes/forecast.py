"""Locked local comparison with counterbalanced answer positions and no oracle prices."""
import argparse
import sys

from ..core.data import ROOT,sha
from ..audit.common import command,jsonl,read_rows,grouped
from ..audit.exp97 import check_native
from ..audit.exp143 import BASE as REG,banks
from ..audit.exp145 import BASE as UPDATED
from ..audit.exp147 import BASE as HOLDOUT
from .hypothesis_score import load_scores
from .local import MODELS

BASE=ROOT/"evidence/148-forecast"
SYSTEM="Predict the lower-cost diagnostic strategy. Output only its option digit, 0 or 1."
FIELDS=("01",)


def inputs(folders):
    for folder,predictions in folders:
        check_native(predictions)
        data=read_rows(predictions/"predictions.jsonl.gz")
        for r,p in zip(banks(folder/"bank"),data,strict=True):
            if r["id"]!=p["id"]:
                raise ValueError("Unmatched forecast")
            yield r,p["features"]


def plan(out,folders=((REG,UPDATED/"prediction"),(HOLDOUT,HOLDOUT/"result"))):
    prompts={}
    index=[]
    for r,f in inputs(folders):
        if not r["allowed"]:
            continue
        for mode in ("counts","preview"):
            lines=["PLC diagnosis. Minimize worst-case retest cost plus search work for one use.",
                   "Feedback can condition the next test on reports, but usually requires more planning.",
                   "Ties favor fixed. Each report may have one wrong bit.",
                   f"Reset sites: {r['width']}. Parameter versions: {r['versions']}.",
                   f"Admissible tests: {len(r['allowed'])} of {len(r['all'])}."]
            if mode=="preview":
                lines+=["A limited precheck estimates a possible execution cost saving for feedback.",
                        f"Estimated saving: {f['gap']} points. Additional search estimate: "
                        f"{f.get('patterns',0)*(1<<f.get('worlds',0))} thousandths of a point."]
            row=dict(id=r["id"],group=r["group"],mode=mode)
            for side in (0,1):
                options=["fixed","feedback"][::1-2*side]
                text="\n".join(lines+[f"{i}: {s}" for i,s in enumerate(options)]+["Which is cheaper?"])
                key=sha(text.encode())
                prompts[key]=text
                row[str(side)]=key
            index.append(row)
    jsonl(out/"prompts.jsonl.gz",(dict(key=k,text=t) for k,t in sorted(prompts.items())))
    jsonl(out/"index.jsonl.gz",index)
    return dict(pairs=len(index),prompts=len(prompts),system=SYSTEM)


def freeze(out,base=BASE):
    check_native(base/"plan")
    predictions={m:load_scores(base,m,SYSTEM,FIELDS) for m in MODELS}
    rows=[]
    for item in read_rows(base/"plan/index.jsonl.gz"):
        for m,proposals in predictions.items():
            guesses=[int(proposals[item[str(side)]][0])^side for side in (0,1)]
            rows.append(dict(item,model=m,predictions=guesses,stable=guesses[0]==guesses[1]))
    jsonl(out/"decisions.jsonl.gz",rows)
    return {k:dict(pairs=len(v),stable=sum(r["stable"] for r in v))
            for k,v in grouped(rows,lambda r:r["model"]+"."+r["mode"]).items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--plan",action="store_true")
    modes.add_argument("--generate",choices=MODELS)
    args,sys.argv[1:]=parser.parse_known_args()
    if args.generate:
        from .propose_local import inference
        inference(BASE/args.generate,args.generate,"mps",BASE,FIELDS,SYSTEM)
    else:
        command(plan if args.plan else freeze,__doc__)
