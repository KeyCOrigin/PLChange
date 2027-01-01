"""Synthetic report geometry, not PLC intake. All seven binary partitions of four resets."""
from collections import Counter
from itertools import combinations

from ..core.data import ROOT
from ..verification.bounded import recommend
from ..verification.routing import solve,verify
from .common import command,jsonl,grouped

BASE=ROOT/"evidence/160-lower-bound"
SCHEDULES={"flat":[2]*7,"skew":[2,5,20,12,150,100,2],"reverse":[120,2,80,2,8,150,40]}


def scenario(parts,dts):
    bank={}
    for m in parts:
        dt=dts[m-1]
        # 8 equal output bits give a binary partition robust to one flipped bit.
        job=dict(cut=8,times=[dt*i for i in range(16)])
        traces=["0"*16]+["0"*8+("8" if m>>j&1 else "0")*8 for j in range(4)]
        bank[str(m)]=(job,[[traces]])
    return bank


def cases():
    for schedule,dt in SCHEDULES.items():
        for n in range(1,8):
            for parts in combinations(range(1,8),n):
                yield schedule+"."+"".join(map(str,parts)),scenario(parts,dt)


def score(bank,r,ref):
    p=r["plan"]
    verify(bank,4,dict(choice=p,**ref))
    a,b=ref["fixed"],ref["feedback"]
    if p["status"]!=a["status"] or b["status"]!=a["status"]:
        raise ValueError("Inconsistent feasibility")
    if a["status"]!="planned":
        return "unresolved"
    if p["price"]<b["price"]:
        raise ValueError("Impossible saving")
    if p["price"]==b["price"]:
        return "optimal"
    return "missed" if r["choice"]=="fixed" else "suboptimal"


def run(out):
    rows=[]
    for k,bank in cases():
        r=recommend(bank,4)
        ref=solve(bank,4,["fixed","feedback"])
        rows.append(dict(id=k,plans=ref,result=r,status=score(bank,r,ref)))
    jsonl(out/"controls.jsonl.gz",rows)
    jsonl(out/"misses.jsonl.gz",[r for r in rows if r["status"] in ("missed","suboptimal")])
    return {g:dict(Counter(t["status"] for t in rs)) for g,rs in grouped(rows,lambda r:r["id"].split(".")[0]).items()}


if __name__=="__main__":
    command(run,__doc__)
