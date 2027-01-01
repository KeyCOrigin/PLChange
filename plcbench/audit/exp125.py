"""Transfer the same solver across both prior batches and a sealed repository holdout."""
import argparse
from collections import Counter
import sys

from ..core.data import ROOT, dump, sha, write
from ..networks.chains import instantiate,signature
from ..networks.reachable import admit,resolve
from ..networks.sim import probes
from ..networks.study import compiled,traces
from ..verification.priced import COUNT,catalogue,compare,total
from ..verification.retest import clocks
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp124 import samples

FOURTH = ROOT/"evidence/133-transfer"
REG = ROOT/"evidence/125-regression"
BLIND = ROOT/"evidence/127-transfer"


def experiments(blind):
    """An anonymous template is counted once per batch. Source-specific contexts may differ."""
    cases, nets, jobs = {}, {}, {}
    for r in samples(blind):
        for condition in ("baseline","source"):
            context = r["context"] if condition=="source" else {}
            net = resolve(r["net"],context) if context else r["net"]
            identity = [condition,r["batch"],r["key"],context]
            key = sha(dump(identity).encode())[:20]
            if key not in cases:
                configs,actions = [],{}
                for code,instance in instantiate(net):
                    if nets.setdefault(code,instance)!=instance:
                        raise ValueError("Network collision")
                    configs.append(code)
                    for job in probes(instance):
                        tag = signature([job["signals"],job["times"]])
                        actions[tag] = dict(job,probe=tag)
                for code in configs:
                    jobs.setdefault(code,{}).update(actions)
                cases[key] = dict(id=key,batch=r["batch"],kind=condition,template=r["key"],
                                  topology=r["topology"],novel=r["novel"],symbolic=r["symbolic"],
                                  versions=configs,width=r["width"],context=context,actions=sorted(actions),
                                  sources=[])
            cases[key]["sources"].append(dict(repo=r["repo"],blob=r["blob"],prior_owner=r["prior_owner"]))
    return cases,nets,jobs


def native(blind,out):
    cases,nets,menus = experiments(blind)

    def jobs(k,net):
        for tag,job in sorted(menus[k].items()):
            for i,ts in enumerate(clocks(job["times"])):
                yield dict(job,probe=f"{tag}/{i}",times=ts)

    rows,builds = compiled(nets,jobs)
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",builds)
    return dict(cases=len(cases),instances=len(nets),traces=len(rows))


def library(blind):
    base = FOURTH if blind=="fourth" else (BLIND if blind else REG)
    check_native(base/"capture")
    cases,nets,menus = experiments(blind)
    records = read_rows(base/"capture/native.jsonl.gz")
    refs = {(r["key"],r["probe"]):r["paths"] for r in records}
    if len(refs)!=len(records):
        raise ValueError("Duplicate native run")
    raw = {}
    for k,menu in menus.items():
        for name,job in menu.items():
            paths = []
            for i,ts in enumerate(clocks(job["times"])):
                measurement = refs.pop((k,f"{name}/{i}"))
                if traces(nets[k],dict(job,times=ts))!=measurement:
                    raise ValueError("Runtime mismatch")
                paths.append(measurement)
            raw[k,name] = paths
    if refs:
        raise ValueError("Unexpected native trials")
    return cases,nets,menus,raw


def prepare(case,menus,raw):
    versions = case["versions"]
    bank,admission = {},{}
    for tag in case["actions"]:
        job = menus[versions[0]][tag]
        groups = [raw[k,tag] for k in versions]
        if case["kind"]=="source":
            ok,proof = admit(case["context"],job,groups)
            admission[tag] = dict(ok=ok,proof=proof)
            if not ok:
                continue
        bank[tag] = (job,groups)
    return bank,admission


def labels(case):
    return list(range(case["width"]))*len(case["versions"])


def section(case,bank):
    result = {}
    for view in ("sink","full","mixed"):
        if view=="mixed" and case["kind"]=="baseline":
            continue
        table,costs = catalogue(bank,case["width"],view)
        if view!="mixed":
            result[view+"_count"] = compare(labels(case),table,costs,COUNT)
        if case["kind"]=="source":
            result[view] = compare(labels(case),table,costs)
    return result


def choice(rows,uses=1,fee=1):
    menus = {f"{v}.{name}":p for v in ("sink","full","mixed") for name,p in rows[v].items()}
    opts = {k:p for k,p in menus.items() if "price" in p}
    if not opts:
        return None
    key = min(opts,key=lambda k:(total(opts[k],uses,fee),k))
    run = min(opts,key=lambda k:(opts[k]["price"],k))
    return dict(oracle=key, lower=total(opts[key],uses,fee),execute=run,
                portfolio=1000*uses*opts[run]["price"]+fee*sum(r["work"] for r in menus.values()))


def summary(rows,view):
    plans = [r["plans"][view] for r in rows]
    ok = [r for r in plans if "price" in r["fixed"]]
    return dict(n=len(plans),solved=len(ok),
                gain=sum(r["feedback"]["price"]<r["fixed"]["price"] for r in ok),
                fixed=sum(r["fixed"]["price"] for r in ok),
                feedback=sum(r["feedback"]["price"] for r in ok),
                net_gain=sum(total(r["feedback"])<total(r["fixed"]) for r in ok))


def report(rows):
    ans = {}
    for batch,rs in grouped(rows,lambda r:r["batch"]).items():
        old = [r for r in rs if r["kind"]=="baseline"]
        src = [r for r in rs if r["kind"]=="source"]
        symbolic = [r for r in old if r["symbolic"]]
        results = dict(named=summary(symbolic,"full_count"),all=summary(old,"full_count"),
                       named_sink=summary(symbolic,"sink_count"),
                       named_novel=summary([r for r in symbolic if r["novel"]],"full_count"),
                       constrained=summary(src,"full_count"),source_sink=summary(src,"sink_count"),
                       cost=summary(src,"mixed"),blocked=sum(r["rejected"] for r in src),
                       tried=sum(len(r["actions"]) for r in src),
                       oracle=dict(Counter(r["choice"]["oracle"] for r in src if r["choice"])))
        if batch in ("first","second"):
            prev = {"first":(14,12,15,15),"second":(14,11,18,17)}
            if tuple(results["named"][k] for k in ("n","solved","fixed","feedback"))!=prev[batch]:
                raise ValueError("Exp120 totals drifted")
        ans[batch]=results
    return ans


def run(blind,out):
    cases,nets,menus,raw = library(blind)
    rows,proofs,blocked,failures = [],[],[],[]
    for key,case in cases.items():
        bank,admission = prepare(case,menus,raw)
        rejected = len(case["actions"])-len(bank)
        for tag,value in admission.items():
            rec = dict(id=key,action=tag,**value)
            proofs.append(rec)
            if not value["ok"]:
                blocked.append(rec)
        plans = section(case,bank)
        row = dict(case,plans=plans,rejected=rejected,
                   choice=choice(plans) if case["kind"]=="source" else None)
        rows.append(row)
        if "price" not in plans["full_count"]["fixed"]:
            failures.append(dict(id=key,template=case["template"],failure=plans["full_count"]["fixed"]))
    jsonl(out/"jobs.jsonl.gz",(dict(version=k,job=j) for k,m in menus.items() for j in m.values()))
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"admission.jsonl.gz",proofs)
    jsonl(out/"blocked.jsonl.gz",blocked)
    jsonl(out/"unresolved.jsonl.gz",failures)
    return report(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--holdout",action="store_true")
    group.add_argument("--fourth",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(lambda out:(native if args.native else run)("fourth" if args.fourth else args.holdout,out),__doc__)
