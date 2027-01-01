"""Reopen both sealed holdouts for the same parametric and boundary input regression."""
import argparse
from itertools import product
import sys

from ..core.data import write,ROOT
from ..networks.chains import instantiate,signature
from ..networks.study import compiled,traces
from ..networks.sim import probes
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp124 import samples
from .exp125 import BLIND,FOURTH
from .exp135 import evaluate

BASE = ROOT/"evidence/136-topologies"


def setup():
    items,nets = {},{}
    for batch in (True,"fourth"):
        for r in samples(batch):
            if not r["novel"]:
                continue
            key = r["topology"]
            if key in items:
                continue
            blocks = []
            i = 0
            for kind,_,e in r["net"]["blocks"]:
                timer = kind in ("ton","tof")
                blocks.append([kind,f"p{i}" if timer else 0,e])
                i += int(timer)
            net = dict(r["net"],blocks=blocks)
            versions,actions = [],{}
            for name,n in instantiate(net):
                versions.append(name)
                nets[name]=n
                for job in probes(n):
                    tag = signature([job["signals"],job["times"]])
                    actions[tag]=dict(job,probe=tag,original=True)
            high = (1<<net["ports"])-1
            for p,x,c in product((7,10,11,14,20,21),range(high+1),(7,8,9,16)):
                words = [x]*c+[high^x]*(16-c)
                times = [p*j for j in range(16)]
                tag = signature([words,times])
                actions.setdefault(tag,dict(probe=tag,times=times,signals=words,cut=8,original=False))
            items[key]=dict(topology=key,template=r["key"],batch=r["batch"],width=r["width"],
                            versions=versions,actions=actions)
    if len(items)!=7:
        raise ValueError("Different holdout")
    return items,nets


def native(out):
    items,nets=setup()
    def jobs(k,net):
        item, = [r for r in items.values() if k in r["versions"]]
        for tag,j in item["actions"].items():
            for i,ts in enumerate(clocks(j["times"])):
                yield dict(j,probe=f"{tag}/{i}",times=ts)
    rows,builds = compiled(nets,jobs)
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",builds)
    return dict(traces=len(rows),networks=len(nets))


def run(out):
    check_native(BASE/"capture")
    items,nets=setup()
    raw=read_rows(BASE/"capture/native.jsonl.gz")
    refs={(r["key"],r["probe"]):r["paths"] for r in raw}
    if len(refs)!=len(raw):
        raise ValueError("Repeated trial")
    old={}
    for source in (BLIND,FOURTH):
        check_native(source/"result")
        for r in read_rows(source/"result/policies.jsonl.gz"):
            if r["novel"] and r["kind"]=="baseline":
                old[r["topology"]]=r["plans"]["full_count"]
    scores,report=[],{}
    for key,r in items.items():
        bank={}
        for tag,j in r["actions"].items():
            groups=[]
            for name in r["versions"]:
                paths=[]
                for i,times in enumerate(clocks(j["times"])):
                    value=refs.pop((name,f"{tag}/{i}"))
                    if value!=traces(nets[name],dict(j,times=times)):
                        raise ValueError("Different runtime output")
                    paths.append(value)
                groups.append(paths)
            bank[tag]=(j,groups)
        original={tag:job for tag,job in bank.items() if job[0]["original"]}
        def summary(t):
            return [t[v].get("price") for v in ("fixed","feedback")]
        entry = dict(original=summary(old[key]))
        for stage,subset in (("param",original),("expanded",bank)):
            p = evaluate(subset,r["width"],len(r["versions"]))
            scores.append(dict(topology=key,batch=r["batch"],condition=stage,policies=p))
            entry[stage] = summary(p["full"]["plans"])
            entry[stage+"_cost"] = summary(p["mixed"]["plans"])
        report[r["template"][:6]]=entry
    if refs:
        raise ValueError("Extra native outcomes")
    jsonl(out/"cases.jsonl.gz",items.values())
    jsonl(out/"policies.jsonl.gz",scores)
    jsonl(out/"failures.jsonl.gz",(r for r in scores if
          "price" not in r["policies"]["full"]["plans"]["fixed"]))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(native if args.native else run,__doc__)
