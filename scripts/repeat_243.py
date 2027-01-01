"""Repeat the pinned one-snapshot task offline without writing into the historical model archives."""
from argparse import ArgumentParser
import os
from pathlib import Path
from plcbench.audit import exp241,exp242,exp243
from plcbench.audit.common import digest,read_rows
from plcbench.core.data import read,write
from plcbench.correction import FIELDS,SYSTEM
from plcbench.probes.local import MODELS
from plcbench.probes.propose_local import inference


def compare(name,folder):
    ref=exp243.BASE/name
    old,now=(read(p/"run.json") for p in (ref,folder))
    for k in ("name","revision","artifacts","source","codes","system"):
        if old[k]!=now[k]:
            raise ValueError("changed "+k)
    a,b=(read_rows(p/"scores.jsonl.gz") for p in (ref,folder))
    diffs=[]
    for x,y in zip(a,b,strict=True):
        if (x["key"],x["ids_sha"])!=(y["key"],y["ids_sha"]):
            raise ValueError("model inputs differ")
        if x["steps"]!=y["steps"] or x["proposals"]!=y["proposals"]:
            diffs.append(dict(key=x["key"],ranking_changed=x["proposals"]!=y["proposals"]))
    return dict(model=name,inputs=len(a),exact=len(a)-len(diffs),
                changed_top=sum(r["ranking_changed"] for r in diffs),different=diffs)


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--device",choices=("mps","cpu"),default="mps")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    exp241.verify()
    if not args.check:
        work=Path(os.environ["PLC239"])/"model"
        if digest(work/"plan/prompts.jsonl.gz")!=read(exp242.BASE/"result/summary.json")["source"]:
            raise ValueError("first reconstruct the original prompt set")
        for name in MODELS:
            inference(args.out/name,name,args.device,work,FIELDS,SYSTEM)
    result=[compare(n,args.out/n) for n in MODELS]
    if args.check:
        if read(args.out/"comparison.json")!=result:
            raise ValueError("repeat summary changed")
    else:
        write(args.out/"comparison.json",result)
    for row in result:
        print(row["model"],row["exact"],"/",row["inputs"],"exact score matches",row["changed_top"],"changed top tokens")
