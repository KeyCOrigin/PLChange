"""Query an archived priced campaign one report at a time, offline and read only."""
import argparse
from functools import lru_cache
import re

from ..audit.common import read_rows
from ..audit.exp97 import check_native
from ..audit.exp125 import REG,BLIND,FOURTH,experiments
from ..audit.exp135 import BASE as SOURCE,setup,feed
from ..core.data import dump
from ..networks.study import traces
from .acquire import fields
from .priced import total
from .retest import clocks
from .strategy import encode_options

COHORTS = {"previous":(REG,False),"third":(BLIND,True),"fourth":(FOURTH,"fourth")}


@lru_cache(maxsize=4)
def records(batch):
    if batch not in (*COHORTS,"source"):
        raise ValueError("Unrecognized batch")
    root = SOURCE if batch=="source" else COHORTS[batch][0]
    check_native(root/"result")
    rows = read_rows(root/"result/policies.jsonl.gz")
    if batch=="source":
        return {r["name"]:r for r in rows if "." in r["name"] and r["name"].split(".")[0]
                in ("gated","loose","uncertain")}
    return {r["id"]:r for r in rows if r["kind"]=="source"}


@lru_cache(maxsize=24)
def restore(batch,key):
    row = records(batch)[key]
    if batch=="source":
        modes,_ = feed(key.split("."))
        networks,menus=setup()
        return row["results"]["mixed"]["plans"],[networks[n] for n in modes],menus[modes[0]]
    _,nets,menus = experiments(COHORTS[batch][1])
    return row["plans"]["mixed"],[nets[n] for n in row["versions"]],menus[row["versions"][0]]


@lru_cache(maxsize=128)
def observations(batch,key,token):
    _,nets,menu = restore(batch,key)
    width = len(nets[0]["blocks"])
    tag,m = token.split(":")
    job = menu[tag]
    words = [v for n in nets for v in encode_options(
        [traces(n,dict(job,times=times)) for times in clocks(job["times"])],width,int(m))]
    reads = [f"q{width-1}@{j}" for j in range(8,16)]+fields(int(m))
    action = dict(test=token,cut=job["cut"],times=job["times"],signals=job["signals"],
                  reads=reads,price=1000+20*int(m).bit_count()+job["times"][-1])
    return words,action


def dispatch(history=(),*,batch="source",key="gated.ready",algorithm="auto",uses=1,fee=1):
    if (algorithm not in ("auto","fixed","feedback") or type(uses)!=int or uses<1
            or type(fee)!=int or fee<0 or key not in records(batch)):
        raise ValueError("Bad campaign, planner or cost settings")
    plans,nets,_ = restore(batch,key)
    width = len(nets[0]["blocks"])
    if plans["fixed"]["status"]=="unresolved":
        if history:
            raise ValueError("Unresolved campaign has no scheduled trial")
        return dict(status="unresolved",pair=plans["fixed"]["pair"],worlds_per_config=width)
    bills = {name:total(p,uses,fee) for name,p in plans.items()}
    if algorithm=="auto":
        algorithm = min(bills,key=lambda n:(bills[n],n!="fixed"))
    p = plans[algorithm]
    node = p.get("tree")
    candidates = set(range(width*len(nets)))
    cost = 0
    result = dict(batch=batch,key=key,planner=algorithm,standalone_millipoints=bills,
                  portfolio_millipoints=fee*sum(x["work"] for x in plans.values())+
                  uses*1000*min(x["price"] for x in plans.values()),
                  worst_price=p["price"],worst_trials=p["rounds"])
    for i in range(len(history)+1):
        stages = sorted({j%width for j in candidates})
        result.update(spent=cost,stages=stages,worlds=sorted(candidates))
        if not candidates or len(stages)==1:
            if i!=len(history):
                raise ValueError("Trailing report after terminal state")
            if not candidates:
                return dict(result,status="inconsistent")
            if node is not None and node.get("stage")!=stages[0]:
                raise ValueError("Corrupt terminal")
            return dict(result,status="identified",stage=stages[0])
        token = node["test"] if node is not None else p["fixed"][i]
        values,action = observations(batch,key,token)
        if i==len(history):
            return dict(result,status="request",action=action)
        entry = history[i]
        if not isinstance(entry,dict) or entry.get("test")!=token:
            raise ValueError("The report must use the requested test")
        bits = entry.get("bits")
        if not isinstance(bits,str) or not re.fullmatch("[01]+",bits) or len(bits)!=len(action["reads"]):
            raise ValueError("One binary digit per requested signal")
        cost += action["price"]
        candidates = {j for j in candidates if int(bits,2) in values[j]}
        if candidates and node is not None:
            node = node["branches"][str(sum(1<<j for j in candidates))]
    raise AssertionError("Non-terminating dispatch")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",nargs="*",help="Copy each returned token, then = and the measured bits")
    p.add_argument("--batch",choices=[*COHORTS,"source"],default="source")
    p.add_argument("--key",default="gated.ready")
    p.add_argument("--algorithm",choices=["auto","fixed","feedback"],default="auto")
    p.add_argument("--uses",type=int,default=1)
    p.add_argument("--fee",type=int,default=1,help="Milli-points per unit of solver work")
    p.add_argument("--list",action="store_true")
    a=p.parse_args()
    if a.list:
        for key,row in records(a.batch).items():
            print(dump(dict(key=key,template=row.get("template"),batch=row.get("batch",a.batch))))
        return
    try:
        history = [dict(test=t.partition("=")[0],bits=t.partition("=")[2]) for t in a.reports]
        print(dump(dispatch(history,batch=a.batch,key=a.key,algorithm=a.algorithm,uses=a.uses,fee=a.fee)))
    except (KeyError,ValueError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
