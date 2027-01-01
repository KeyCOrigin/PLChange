"""Align cut and start around the real heartbeat preset, keeping the alarm feedback."""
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

BASE = ROOT/"evidence/123b-boundary"


def tests():
    for p, start, level in product((20,125,167,200,250,334), range(4), range(2)):
        expiry = start+1+(999+p)//p
        for cut in sorted({8, *range(max(4,expiry-6),expiry+3)}):
            if (cut+7)*p+1 >= 5000:
                continue
            yield dict(tag=f"{p}-{start}-{level}-{cut}",period=p,cut=cut,start=start,
                       level=level,signals=[level+2*int(i==start) for i in range(cut+8)])


def times(t):
    return clocks([t["period"]*i for i in range(t["cut"]+8)])


def native(out):
    net = setup()[0]
    net["blocks"][2][1] = 1000
    rows = []
    with build_networks({"wait":net}, heartbeat={"wait":"closed"}) as (execute, info):
        for t in tests():
            for i,ts in enumerate(times(t)):
                paths = [execute("wait",t["signals"],ts,t["cut"],mask) for mask in (0,1,2,4)]
                rows.append(dict(key=t["tag"],clock=i,paths=paths))
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",info)
    return dict(traces=len(rows))


def measure(paths, sink):
    def encode(path):
        return sum((int(x) >> (2 if sink else 0)) << (3*i) for i,x in enumerate(path[-8:]))
    sets = [{encode(row[k]):i for i,row in enumerate(paths)} for k in (1,2,3)]
    return [min(((a^b).bit_count(),s[a],t[b]) for a,b in product(s,t))
            for s,t in combinations(sets,2)]


def choose(rows,field,errors):
    best = {}
    for t in rows:
        mask = sum(1<<i for i,r in enumerate(t[field]) if r[0]>2*errors)
        cost = (t["cut"]+7)*t["period"]
        best[mask] = min(best.get(mask,(10**9,"")), (cost,t["tag"]))
    for n in (1,2,3):
        candidates = [dict(total_ms=sum(best[m][0] for m in group),tests=[best[m][1] for m in group])
                      for group in combinations(best,n) if all(any(m>>i&1 for m in group) for i in range(3))]
        if candidates:
            return min(candidates,key=lambda r:r["total_ms"])
    return None


def run(out):
    check_native(BASE/"capture")
    raw = read_rows(BASE/"capture/native.jsonl.gz")
    refs = {(r["key"],r["clock"]):r["paths"] for r in raw}
    rows = []
    for t in tests():
        paths = []
        for i,ts in enumerate(times(t)):
            record = refs.pop((t["tag"],i))
            if record!=[simulate(t["signals"],ts,1000,a,"closed",t["cut"])[0] for a in (None,0,1,2)]:
                raise ValueError("Reachable trial mismatch")
            paths.append(record)
        rows.append(dict(t,all=measure(paths,False),sink=measure(paths,True),nominal=measure(paths[:1],False)))
    if refs or len(raw)!=sum(1 for t in tests() for _ in times(t)):
        raise ValueError("Unexpected trial")
    jsonl(out/"distances.jsonl.gz",rows)
    jsonl(out/"failed_single.jsonl.gz",(r for r in rows if any(v[0]<3 for v in r["all"])))
    plans = {}
    for k,ts in (("base",[r for r in rows if r["period"]==20 and r["cut"]==8]),
                 ("20ms",[r for r in rows if r["period"]==20]), ("pool",rows)):
        plans[k] = {f"{f}{e}":choose(ts,f,e) for f,e in
                    (("all",1),("all",0),("all",2),("sink",1),("nominal",1))}
    return dict(tests=len(rows),traces=len(raw),plans=plans)


if __name__ == "__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(native if args.native else run,__doc__)
