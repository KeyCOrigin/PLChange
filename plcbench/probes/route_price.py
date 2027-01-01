"""Local-only price selection under balanced orders and a calculator intervention."""
import argparse
import sys

from ..core.data import ROOT,sha
from ..audit.common import command,jsonl,read_rows,grouped
from ..audit.exp97 import check_native
from ..audit.exp128 import BASE as DENSE
from ..audit.exp128b import BASE as REDUCED,compare_use
from ..verification.priced import total
from .hypothesis_score import load_scores
from .local import MODELS

BASE = ROOT/"evidence/134-local"
SYSTEM = "Select the cheaper guaranteed PLC verification plan. Answer with a single digit, 0 or 1."
FIELDS = ("01",)


def plan(out):
    samples, prompts = [],{}
    for base,kind in ((DENSE,"dense"),(REDUCED,"reduced")):
        check_native(base)
        for row in read_rows(base/"policies.jsonl.gz"):
            if base==DENSE and row["test"]!="all":
                continue
            policies = row["results" if base==DENSE else "policies"]
            plans = [policies[k] for k in ("fixed","feedback")]
            first = compare_use(policies)["first"]
            for count in (1,first-1,first,100):
                costs = [total(p,count) for p in plans]
                if costs[0]==costs[1]:
                    raise ValueError("Tie")
                for mode in ("raw","calculator"):
                    item = dict(id=row["id"],kind=kind,count=count,mode=mode,cost=costs)
                    for side in (0,1):
                        text = [f"Each plan will be reused {count} times. Both are correct.",
                                "Total cost = work + 1000 * uses * (1000 * trials + 20 * extra_bits + span_ms)."]
                        for j in (0,1):
                            p = plans[j^side]
                            a,b,c = p["path"]
                            line = f"{j}: work={p['work']}, trials={a}, extra_bits={b}, span_ms={c}"
                            if mode=="calculator":
                                line += f", total cost={costs[j^side]}"
                            text.append(line)
                        msg = "\n".join(text+["Which plan has the lower total cost?"])
                        key = sha(msg.encode())
                        prompts[key] = msg
                        item[str(side)] = key
                    samples.append(item)
    jsonl(out/"prompts.jsonl.gz",(dict(key=k,text=t) for k,t in sorted(prompts.items())))
    jsonl(out/"index.jsonl.gz",samples)
    return dict(pairs=len(samples),prompts=len(prompts),system=SYSTEM,fields=FIELDS)


def score(out):
    check_native(BASE/"plan")
    scores = {model:load_scores(BASE,model,SYSTEM,FIELDS) for model in MODELS}
    rows = []
    for r in read_rows(BASE/"plan/index.jsonl.gz"):
        gold = int(r["cost"][1]<r["cost"][0])
        choices = dict(first=[0,1],fewer_reads=[1,1],less_search=[0,0],exact=[gold,gold])
        for model,vals in scores.items():
            choices[model] = [int(vals[r[str(s)]][0])^s for s in (0,1)]
        for method,answers in choices.items():
            rows.append(dict(r,method=method,answers=answers,gold=gold,hits=answers.count(gold),
                             stable=answers[0]==answers[1],
                             regret=sum(r["cost"][x]-r["cost"][gold] for x in answers)))
    jsonl(out/"choices.jsonl.gz",rows)
    jsonl(out/"errors.jsonl.gz",(r for r in rows if r["hits"]!=2))
    return {k:dict(pairs=len(v),correct=sum(r["hits"] for r in v),both=sum(r["hits"]==2 for r in v),
                   stable=sum(r["stable"] for r in v),extra_millipoints=sum(r["regret"] for r in v))
            for k,v in grouped(rows,lambda r:r["mode"]+"."+r["method"]).items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--plan",action="store_true")
    mode.add_argument("--generate",choices=MODELS)
    args,sys.argv[1:]=p.parse_known_args()
    if args.generate:
        from .propose_local import inference
        inference(BASE/args.generate,args.generate,"mps",BASE,FIELDS,SYSTEM)
    else:
        command(plan if args.plan else score,__doc__)
