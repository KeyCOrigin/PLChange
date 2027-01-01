"""After holdout, restore cross-file presets and all four calls. Keep the initial 0/4 intact."""
import argparse
from pathlib import Path
import sys

from ..core.data import write
from ..networks.capfeed import BASE,DEFAULTS,circuit,jobs,verify
from ..networks.sim import probes
from ..networks.study import traces,compiled
from ..verification.priced import catalogue,compare,reduce_actions,audit,COUNT
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp124 import samples
from .exp125 import experiments


def setup():
    check_native(BASE/"binding")
    nets = dict(loose=circuit("loose"),gated=circuit(),perturbed=circuit(timeout=3001))
    menus = {k:{j["probe"]:j for j in jobs()} for k in nets}
    all_cases,_,tables = experiments("fourth")
    for r in samples("fourth"):
        if not r["novel"]:
            continue
        name = r["key"][:6]
        c, = [x for x in all_cases.values() if x["kind"]=="baseline" and x["template"]==r["key"]]
        net = dict(r["net"],blocks=[[kind,DEFAULTS[l],expr] for l,(kind,_,expr)
                            in zip(r["lines"],r["net"]["blocks"],strict=True)])
        nets[name] = net
        m = {k:tables[c["versions"][0]][k] for k in c["actions"]}
        m.update({"retime"+j["probe"]:dict(j,probe="retime"+j["probe"]) for j in probes(net)})
        menus[name]=m
    if len(nets)!=7:
        raise ValueError("Changed cohort")
    return nets,menus


def native(out):
    nets,menus = setup()
    def tests(k,net):
        for tag,job in menus[k].items():
            for i,ts in enumerate(clocks(job["times"])):
                yield dict(job,probe=f"{tag}/{i}",times=ts)
    rows,builds = compiled(nets,tests)
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",builds)
    return dict(tasks=len(nets),traces=len(rows))


def data():
    nets,menus=setup()
    check_native(BASE/"capture")
    raw=read_rows(BASE/"capture/native.jsonl.gz")
    refs={(r["key"],r["probe"]):r["paths"] for r in raw}
    checked={}
    if len(raw)!=len(refs):
        raise ValueError("Duplicate")
    for k,menu in menus.items():
        for tag,job in menu.items():
            rows = []
            for i,ts in enumerate(clocks(job["times"])):
                value = refs.pop((k,f"{tag}/{i}"))
                if traces(nets[k],dict(job,times=ts))!=value:
                    raise ValueError("Changed native trace")
                rows.append(value)
            checked[k,tag] = rows
    if refs:
        raise ValueError("Extra runs")
    return nets,menus,checked


def sectors():
    for name in ("gated","loose","uncertain"):
        for scope in ("all","20ms","ready","disabled","invalid"):
            yield name,scope


def feed(test):
    name,scope = test
    modes = ["gated","perturbed"] if name=="uncertain" else [name]
    def fits(t):
        dt,enable,valid,_ = t.split("-")
        return dict(all=True,ready=enable=="ready" and valid=="high",disabled=enable=="off",
                    invalid=valid=="low",**{"20ms":dt=="20"})[scope]
    return modes,fits


def evaluate(bank,width,versions):
    record = {}
    y = list(range(width))*versions
    for view in ("sink","full","mixed"):
        table,costs=catalogue(bank,width,view)
        t,c,w=reduce_actions(y,table,costs)
        weights=(1000,20,1) if view=="mixed" else COUNT
        result=compare(y,t,c,weights)
        for rule in result.values():
            rule["work"]+=w
            if rule["status"]=="unresolved":
                a,b=rule["pair"]
                rule["common"]={k:min(s[a]&s[b]) for k,s in table.items()}
            audit(y,table,costs,rule,weights)
        record[view]=dict(plans=result,raw=len(table),retained=len(t))
    return record


def run(out):
    nets,menus,raw=data()
    results,totals = [],{}
    def score(name,modes,keep):
        k=modes[0]
        bank={tag:(job,[raw[v,tag] for v in modes]) for tag,job in menus[k].items() if keep(tag)}
        result=evaluate(bank,len(nets[k]["blocks"]),len(modes))
        results.append(dict(name=name,actions=list(bank),results=result))
        totals[name]={v:[r["plans"][a].get("price") for a in ("fixed","feedback")] for v,r in result.items()}
    for k in sorted(nets):
        if k in ("loose","gated","perturbed"):
            continue
        for use in (False,True):
            score(k+(".retimed" if use else ".same"),[k],lambda tag:tag.startswith("retime")==use)
    for test in sectors():
        score(".".join(test),*feed(test))
    jsonl(out/"policies.jsonl.gz",results)
    jsonl(out/"unresolved.jsonl.gz",(r for r in results if "price" not in r["results"]["full"]["plans"]["fixed"]))
    jsonl(out/"jobs.jsonl.gz",(dict(k=k,job=j) for k,m in menus.items() for j in m.values()))
    return totals


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--native",action="store_true")
    mode.add_argument("--cache",type=Path)
    args,sys.argv[1:]=p.parse_known_args()
    command((lambda out: verify(args.cache,out)) if args.cache else native if args.native else run,__doc__)
