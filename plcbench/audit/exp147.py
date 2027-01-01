"""Paired native replay, admissibility and sealed choices for project holdout and sensitivity."""
from collections import Counter
from copy import deepcopy
import sys

from ..core.data import ROOT,write
from ..networks.chains import signature
from ..networks.linkage import restrictions
from ..networks.sim import probes
from ..networks.study import compiled,traces
from ..verification.retest import clocks
from ..verification.screen import route
from ..verification.preview import preview
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import banks,allowed,decide
from .exp146 import BASE as EXTRACT

BASE=ROOT/"evidence/147-native"


def variants(net):
    variant=deepcopy(net)
    for blk in reversed(variant["blocks"]):
        if blk[0] in ("ton","tof"):
            blk[1]+=1 if blk[1]<86400000 else -1
            return [net,variant]
    raise ValueError("Missing timer")


def setup(source=EXTRACT):
    check_native(source/"result")
    nets,menus={},{}
    cases=[]
    for row in read_rows(source/"result/cases.jsonl.gz"):
        versions=variants(row["net"])
        for label,choices in (("holdout",versions[:1]),("sensitivity",versions)):
            # Keep the nominal action menu equal across the two versions.
            menu={}
            for job in probes(choices[0]):
                k=signature([job["signals"],job["times"]])
                menu[k]=dict(job,probe=k)
            ids=[]
            for net in choices:
                v=signature(net)
                if nets.setdefault(v,net)!=net:
                    raise ValueError("Hash collision")
                menus.setdefault(v,{}).update(menu)
                ids.append(v)
            cases.append(dict(id=row["id"]+"."+label,group=label,versions=ids,actions=sorted(menu),
                              repo=row["repo"],topology=row["shape"],novel=row["novel"],
                              width=row["width"],context=row["context"],status=row["status"]))
    return cases,nets,menus


def native(out,source=EXTRACT):
    _,nets,menus=setup(source)
    def jobs(k,net):
        for name,job in sorted(menus[k].items()):
            for i,ts in enumerate(clocks(job["times"])):
                yield dict(job,probe=f"{name}/{i}",times=ts)
    rows,builds=compiled(nets,jobs)
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",builds)
    return dict(instances=len(nets),runs=len(rows),paths=sum(len(r["paths"]) for r in rows))


def prepare(out,source=EXTRACT,base=BASE):
    cases,nets,menus=setup(source)
    check_native(base/"capture")
    raw=read_rows(base/"capture/native.jsonl.gz")
    table={(r["key"],r["probe"]):r["paths"] for r in raw}
    if len(table)!=len(raw):
        raise ValueError("Duplicate native record")
    grouped_paths={}
    invalid=set()
    failures=[]
    for k,net in nets.items():
        for name,job in menus[k].items():
            paths=[]
            for i,ts in enumerate(clocks(job["times"])):
                actual=table.pop((k,f"{name}/{i}"))
                predicted=traces(net,dict(job,times=ts))
                if actual!=predicted:
                    invalid.add(k)
                    failures.append(dict(key=k,probe=name,clock=i,ts=ts,actual=actual,predicted=predicted))
                paths.append(actual)
            grouped_paths[k,name]=paths
    if table:
        raise ValueError("Extra native rows")
    rows=[]
    skipped=[]
    for case in cases:
        ids=case["versions"]
        if invalid.intersection(ids):
            skipped.append(case)
            continue
        bank,ok,blocked={},[],{}
        for name in case["actions"]:
            job=menus[ids[0]][name]
            groups=[grouped_paths[k,name] for k in ids]
            bank[name]=(job,groups)
            valid,proof=restrictions(case["context"],job,groups)
            if valid:
                ok.append(name)
            else:
                blocked[name]=proof
        rows.append(dict(case,versions=len(ids),instances=ids,allowed=ok,blocked=blocked,all=bank))
    for key,arr in (("banks",rows),("failures",failures),("excluded",skipped)):
        jsonl(out/f"{key}.jsonl.gz",arr)
    return dict(native_mismatches=len(failures),excluded=len(skipped),programs=len(nets),
                groups={k:dict(cases=len(v),tests=sum(len(r["all"]) for r in v),
                               blocked=dict(Counter(t["reason"] for r in v for t in r["blocked"].values())))
                        for k,v in grouped(rows,lambda r:r["group"]).items()})


def predict(out,base=BASE):
    rows=[]
    for r in banks(base/"bank"):
        p=decide(r)
        f=preview(allowed(r),r["width"])
        p["controls"]["optimism"]=p["features"]
        p["controls"]["free_preview"]=preview(r["all"],r["width"])
        rows.append(dict(p,features=f,choice=route(f)))
    jsonl(out/"predictions.jsonl.gz",rows)
    return {k:dict(n=len(v),choices=dict(Counter(s["choice"] for s in v)),
                   reasons=dict(Counter(s["features"]["reason"] for s in v)))
            for k,v in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    mode=sys.argv[1]
    functions={"--native":native,"--prepare":prepare,"--predict":predict}
    if mode not in functions:
        raise ValueError("Specify operation")
    sys.argv.pop(1)
    command(functions[mode],__doc__)
