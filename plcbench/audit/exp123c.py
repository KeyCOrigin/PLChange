"""Minimum cut suffix on the closed wait path including per-run jitter."""
import argparse
from itertools import combinations, product
import sys

from ..core.data import ROOT, write
from ..networks.heartbeat import simulate
from ..networks.native import build_networks
from ..verification.retest import clocks
from .common import command, jsonl, read_rows
from .exp97 import check_native
from .exp123 import setup

BASE = ROOT/"evidence/123c-window"


def jobs():
    for p, cut, bit in product((19,20,21), (2,4,8,45,49,50,51), (0,1)):
        yield f"{p}-{cut}-{bit}", [bit+2]+[bit]*(cut+55), p, cut


def native(out):
    net = setup()[0]
    net["blocks"][2][1] = 1000
    rows = []
    with build_networks({"wait":net}, heartbeat={"wait":"closed"}) as (execute, info):
        for k,signals,p,c in jobs():
            for i,ts in enumerate(clocks([j*p for j in range(len(signals))])):
                paths = [execute("wait",signals,ts,c,mask) for mask in (0,1,2,4)]
                rows.append(dict(key=k,clock=i,paths=paths))
    jsonl(out/"native.jsonl.gz", rows)
    write(out/"build.json",info)
    return dict(traces=len(rows))


def distances(paths,cut,shift):
    sets = [{sum((int(v)>>shift) << (3*i) for i,v in enumerate(r[k][cut:])):j
             for j,r in enumerate(paths)} for k in (1,2,3)]
    pairs = [[(x^y,a[x],b[y]) for x,y in product(a,b)] for a,b in combinations(sets,2)]
    for n in range(1,57):
        mask = (1 << (3*n))-1
        yield [min(((word & mask).bit_count(),i,j) for word,i,j in pair) for pair in pairs]


def run(out):
    check_native(BASE/"capture")
    raw = read_rows(BASE/"capture/native.jsonl.gz")
    refs = {(r["key"],r["clock"]):r["paths"] for r in raw}
    if len(refs)!=len(raw):
        raise ValueError("Duplicate trace")
    rows, plans, failures = [], {}, []
    for k,signals,p,c in jobs():
        paths = []
        for i,ts in enumerate(clocks([j*p for j in range(len(signals))])):
            r = refs.pop((k,i))
            if r != [simulate(signals,ts,1000,a,"closed",c)[0] for a in (None,0,1,2)]:
                raise ValueError("Closed execution mismatch")
            paths.append(r)
        for name,shift,errs,series in (("nominal",0,1,paths[:1]),("clean",0,0,paths),
                                       ("all",0,1,paths),("sink",2,1,paths)):
            best = plans.setdefault(f"{p}.{name}",{})
            for n,d in enumerate(distances(series,c,shift),1):
                mask = sum(1<<i for i,r in enumerate(d) if r[0]>2*errs)
                row = dict(job=k,view=name,suffix=n,distances=d,separates=mask)
                rows.append(row)
                if n==56 and mask!=7:
                    failures.append(row)
                # Shortest maximum suffix first, then total simulated span.
                best[mask] = min(best.get(mask,(1000,)),(n,(n+c-1)*p,k))
    if refs:
        raise ValueError("Unused trace")
    summary = {}
    for k,b in plans.items():
        feasible = [(max(b[x][0] for x in group),n,sum(b[x][1] for x in group),[b[x] for x in group])
                    for n in (1,2,3) for group in combinations(b,n)
                    if all(any(m >> i & 1 for m in group) for i in range(3))]
        summary[k] = dict(min_suffix=min(feasible,default=None),single=b.get(7))
    jsonl(out/"prefixes.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",failures)
    return dict(plans=summary,traces=len(raw))


if __name__ == "__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(native if args.native else run,__doc__)
