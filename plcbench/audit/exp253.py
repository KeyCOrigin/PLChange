"""Order-controlled forced choice. Use paired information only for a separate retrospective test."""
import os
from pathlib import Path
import sys
import re
from ..core.data import ROOT,read,sha
from ..probes.hypotheses import replay
from ..probes.local import MODELS
from ..correction import FIELDS
from .common import command,read_rows,jsonl,grouped,digest
from .exp97 import check_native
from . import exp242,exp252

BASE=ROOT/"evidence/253-choice"
SYSTEM="Compare IEC 61131-3 logic excerpts. Select the more likely defective version by its digit, either 0 or 1."
KEYWORDS=set("if then else elsif end_if case of end_case for to by do end_for while end_while repeat until "
             "end_repeat return exit and or xor not mod true false sel min max limit shl shr abs".split())


def prompts(views,masked):
    seq=["\n".join(s for n,s in rows) for rows,lines in views]
    if masked:
        pattern=r"\b[a-z_]\w*\b"
        vocab=sorted(set(re.findall(pattern,"\n".join(seq)))-KEYWORDS)
        names={k:f"v{i}" for i,k in enumerate(vocab)}
        seq=[re.sub(pattern,lambda m:names.get(m[0],m[0]),s) for s in seq]
    for a,b in (seq,seq[::-1]):
        yield f"Version 0\n{a}\nVersion 1\n{b}\nWhich is more likely to have a functional defect? Digit:"


def plan(out):
    check_native(exp242.BASE/"result")
    prompts_by_key={}
    rows=[]
    for t in read_rows(exp242.BASE/"result/pairs.jsonl"):
        views=exp242.inspect(exp242.pair(t))[1]
        for masked in (False,True):
            keys=[]
            for text in prompts(views,masked):
                key=sha(text.encode())
                keys.append(key)
                prompts_by_key[key]=text
            rows.append(dict(id=t["id"],masked=masked,keys=keys))
    folder=Path(os.environ["PLC239"])/"choice/plan"
    folder.mkdir(exist_ok=True,parents=True)
    path=folder/"prompts.jsonl.gz"
    jsonl(path,[dict(key=k,text=v) for k,v in sorted(prompts_by_key.items())])
    jsonl(out/"jobs.jsonl",rows)
    return dict(unique=len(prompts_by_key),jobs=len(rows),source=digest(path))


def results(name,keys):
    info=read(BASE/name/"run.json")
    if ((info["name"],info["revision"])!=MODELS[name] or info["system"]!=SYSTEM or
        info["source"]!=read(BASE/"plan/summary.json")["source"] or
        info["artifacts"]!=read(ROOT/"evidence/95-collab"/name/"run.json")["artifacts"]):
        raise ValueError("provenance")
    data=read_rows(BASE/name/"scores.jsonl.gz")
    assert len(data)==len(keys) and {r["key"] for r in data}==keys
    scores={}
    for r in data:
        assert replay(r["steps"],FIELDS)==r["proposals"]
        a,b=r["steps"][0]["logits"][0]
        scores[r["key"]]=a-b
    return scores


def report(out):
    check_native(BASE/"plan")
    jobs=read_rows(BASE/"plan/jobs.jsonl")
    keys={k for t in jobs for k in t["keys"]}
    rows=[]
    for name in MODELS:
        values=results(name,keys)
        for t in jobs:
            a,b=[values[k] for k in t["keys"]]
            rows.append(dict(model=name,masked=t["masked"],id=t["id"],direct=a,reverse=-b,
                             rank=exp252.sign(a-b),both=a>0 and b<0,unstable=(a>0)==(b>0)))
    jsonl(out/"paired.jsonl",rows)
    jsonl(out/"failures.jsonl",[r for r in rows if not r["both"]])
    return {k:dict(both=sum(t["both"] for t in v),unstable=sum(t["unstable"] for t in v),
                   direct=sum(t["direct"]>0 for t in v),reverse=sum(t["reverse"]>0 for t in v),
                   **exp252.summarize([t["rank"] for t in v]))
            for k,v in grouped(rows,lambda r:r["model"]+(".masked" if r["masked"] else ".raw")).items()}


if __name__=="__main__":
    if "--generate" in sys.argv:
        from ..probes.propose_local import inference
        name=sys.argv[-1]
        inference(BASE/name,name,"mps",Path(os.environ["PLC239"])/"choice",FIELDS,SYSTEM)
    elif "--plan" in sys.argv:
        sys.argv.remove("--plan")
        command(plan,__doc__)
    else:
        command(report,__doc__)
