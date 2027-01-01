"""Keep a fixed cold-start request while shifting the preset across the sampling boundary."""
import argparse
from itertools import combinations, product
import sys

from ..core.data import ROOT,write
from ..networks.heartbeat import simulate
from ..networks.native import build_networks
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp123 import setup

BASE = ROOT/"evidence/129-threshold"
CUT = 4
LONG = 62


def grid():
    return sorted({(p,1000) for p in range(18,23)} | {(20,pt) for pt in range(998,1003)})


def trials():
    for p,pt in grid():
        for level in (0,1):
            signals = [2+level]+[level]*(CUT+LONG-1)
            for i,ts in enumerate(clocks([j*p for j in range(len(signals))])):
                yield p,pt,level,i,ts,signals


def native(out):
    net = setup()[0]
    nets = {str(pt):dict(net,blocks=[*net["blocks"][:2],["ton",pt,net["blocks"][2][2]]])
            for _,pt in grid()}
    rows = []
    with build_networks(nets,heartbeat={k:"closed" for k in nets}) as (execute,info):
        for p,pt,level,i,ts,signals in trials():
            r = [execute(str(pt),signals,ts,CUT,m) for m in (0,1,2,4)]
            rows.append(dict(period=p,pt=pt,level=level,clock=i,paths=r))
    jsonl(out/"native.jsonl.gz",rows)
    write(out/"build.json",info)
    return dict(traces=len(rows))


def scores(paths,n):
    codes = [{sum(int(v)<<(3*j) for j,v in enumerate(p[i][CUT:CUT+n])):t for t,p in enumerate(paths)}
             for i in (1,2,3)]
    return [min(((a^b).bit_count(),xs[a],ys[b],a,b) for a,b in product(xs,ys))
            for xs,ys in combinations(codes,2)]


def run(out):
    check_native(BASE/"capture")
    raw = read_rows(BASE/"capture/native.jsonl.gz")
    data = {}
    for r,(p,pt,level,i,ts,signals) in zip(raw,trials(),strict=True):
        if (p,pt,level,i)!=(r["period"],r["pt"],r["level"],r["clock"]):
            raise ValueError("Incorrect trial id")
        expected = [simulate(signals,ts,pt,k,"closed",CUT)[0] for k in (None,0,1,2)]
        if expected!=r["paths"]:
            raise ValueError("Runtime mismatch")
        data.setdefault((p,pt,level),[]).append(expected)
    records,failures,report = [],[],{}
    for p,pt in grid():
        result = {}
        for mode in ("nominal","shift"):
            single = pair = None
            for n in range(1,LONG+1):
                options = []
                for level in (0,1):
                    group = data[p,pt,level]
                    d = scores(group[:1] if mode=="nominal" else group,n)
                    options.append([cost for cost,*_ in d])
                    records.append(dict(period=p,pt=pt,mode=mode,level=level,n=n,distance=d))
                    for ix,(cost,a,b,left,right) in enumerate(d):
                        if cost>2:
                            continue
                        delta = left^right
                        shared = left^(delta & -delta)
                        if max((left^shared).bit_count(),(right^shared).bit_count())>1:
                            raise ValueError("Not a collision")
                        failures.append(dict(period=p,pt=pt,mode=mode,level=level,n=n,pair=ix,
                                             clocks=[a,b],words=[left,right],shared=shared))
                if single is None and max(map(min,options))>=3:
                    single = n
                if pair is None and min(map(max,zip(*options)))>=3:
                    pair = n
            result[mode] = [pair,single]
        report[f"{p}-{pt}"] = result
    jsonl(out/"prefixes.jsonl.gz",records)
    jsonl(out/"conflicts.jsonl.gz",failures)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--native",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(native if args.native else run,__doc__)
