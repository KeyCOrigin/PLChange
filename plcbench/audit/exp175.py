"""Lock reachable port tests, measurement views, bounded plans and local forecasts before labels."""
import argparse
from collections import Counter
import sys

from ..core.data import ROOT
from ..networks.trials import actions
from ..networks.timeline import channel
from ..verification.third import fallback
from ..verification.compact import fixed
from ..probes import forecast
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import banks,allowed
from . import exp169,exp171,exp174

BASE=ROOT/"evidence/175-routes"


def prepare(out,source,raw):
    check_native(raw/"result")
    check_native(raw/"capture")
    cases=read_rows(raw/"result/cases.jsonl")
    by_key=grouped(read_rows(raw/"capture/paths.jsonl.gz"),lambda r:r["key"])
    older={t["key"] for t in exp169.tasks(exp171.BASE)} if source!=exp171.BASE else set()
    rows=[]
    rejected=[]
    for t,r in zip(exp169.tasks(source),cases,strict=True):
        if r["id"]!=t["id"]:
            raise ValueError("task order")
        key=r["key"]
        if t["cohort"]=="wide" or r["status"]!="agreed" or key in older:
            reason="prior_projection" if key in older else ("wide" if t["cohort"]=="wide" else r["status"])
            rejected.append(dict(id=r["id"],reason=reason,key=key))
            continue
        records=grouped(by_key[key],lambda x:x["tag"])
        for view,shift in (("end",0),("event",4)):
            bank={}
            for j in actions(t["model"]):
                group=[]
                tag=j["probe"]
                for c,x in enumerate(records[tag]):
                    if x["clock"]!=c:
                        raise ValueError("unordered clock")
                    group.append([channel(p,shift) for p in x["paths"]])
                if len(group)!=31:
                    raise ValueError("short support")
                bank[tag]=[j,[group]]
            rows.append(dict(id=t["id"]+"."+view,case=t["id"],repo=t["repo"],unit=t["unit"],key=key,
                             width=len(t["targets"]),view=view,group=t["cohort"]+"."+view,versions=1,
                             allowed=sorted(bank),all=bank))
    jsonl(out/"banks.jsonl.gz",rows)
    jsonl(out/"excluded.jsonl",rejected)
    return dict(tasks=len(rows)//2,excluded=dict(Counter(r["reason"] for r in rejected)),views=len(rows))


def predict(out,base):
    rows=[]
    for r in banks(base/"bank"):
        b=allowed(r)
        w=r["width"]
        p=fallback(b,w)
        rows.append(dict(id=r["id"],group=r["group"],compact=fixed(b,w),**p))
    jsonl(out/"predictions.jsonl.gz",rows)
    return {k:dict(n=len(v),active=sum(r["choice"]=="feedback" for r in v),
                    reasons=dict(Counter(r["features"]["reason"] for r in v)))
            for k,v in grouped(rows,lambda r:r["group"]).items()}


def main(base,source,raw):
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare",action="store_true")
    modes.add_argument("--plan",action="store_true")
    modes.add_argument("--generate",choices=forecast.MODELS)
    modes.add_argument("--freeze",action="store_true")
    args,sys.argv[1:]=parser.parse_known_args()
    if args.generate:
        from ..probes.propose_local import inference
        inference(base/args.generate,args.generate,"mps",base,forecast.FIELDS,forecast.SYSTEM)
    elif args.plan:
        command(lambda out:forecast.plan(out,[(base,base/"result")]),__doc__)
    elif args.freeze:
        command(lambda out:forecast.freeze(out,base),__doc__)
    elif args.prepare:
        command(lambda out:prepare(out,source,raw),__doc__)
    else:
        command(lambda out:predict(out,base),__doc__)


if __name__=="__main__":
    main(BASE,exp171.BASE,exp174.BASE)
