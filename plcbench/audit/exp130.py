"""Measure native vs simulated time and meter costs of solving already-sealed campaigns."""
import argparse
from collections import Counter
from statistics import median
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import sys

from ..core.data import ROOT,dump
from ..verification.priced import STANDARD,plan,audit,catalogue,compare,reduce_actions
from .common import command,jsonl,read_rows,digest,grouped
from .exp97 import check_native
from .exp125 import REG,BLIND,native,library,labels,prepare,choice
from .exp128 import source,views,BASE as SENSORS

BASE = ROOT/"evidence/130-cost"
WEIGHTS = dict(count=(1,0,0),standard=STANDARD,time=(1000,20,10),bits=(1000,200,1))


def timed(fn,*args):
    start = perf_counter_ns(),process_time_ns()
    result = fn(*args)
    return result,dict(wall=perf_counter_ns()-start[0],cpu=process_time_ns()-start[1])


def measure(y,table,costs,k,view,reference):
    rows = []
    for i in range(3):
        for adaptive in ((False,True) if i%2==0 else (True,False)):
            algo = "feedback" if adaptive else "fixed"
            result,elapsed = timed(plan,y,table,costs,adaptive)
            visits,validation = timed(audit,y,table,costs,result)
            result["checked"] = visits
            if dump(result)!=dump(reference[algo]):
                raise ValueError("Measurement did not reproduce the pinned plan")
            rows.append(dict(id=k,menu=view,algorithm=algo,repeat=i,solve=elapsed,
                             audit=validation,work=result["work"],actions=len(table)))
    return rows


def capture(out):
    rows,overhead = [],[]
    for blind,base in ((False,REG),(True,BLIND)):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            info,build = timed(native,blind,folder)
            for name in ("native.jsonl.gz","build.json"):
                if digest(base/"capture"/name)!=digest(folder/name):
                    raise ValueError("Native timing run differs")
        (cases,_,menus,raw),load = timed(library,blind)
        overhead.append(dict(blind=blind,native=build,validation=load,**info))
        check_native(base/"result")
        for r in read_rows(base/"result/policies.jsonl.gz"):
            if r["kind"]!="source":
                continue
            b = cases[r["id"]]
            bank,_ = prepare(b,menus,raw)
            (table,costs),elapsed = timed(catalogue,bank,r["width"])
            sample = measure(labels(r),table,costs,r["id"],"mixed",r["plans"]["mixed"])
            rows.extend(dict(s,prepare=elapsed) for s in sample)
    check_native(SENSORS)
    prior = {r["id"]:r["results"] for r in read_rows(SENSORS/"policies.jsonl.gz") if r["test"]=="all"}
    for k,r,bank in source(False,prior):
        (table,costs),elapsed = timed(views,bank)
        for view in ("dense","reduced"):
            if view=="dense":
                t,c,w = table,costs,0
                compare_time = dict(wall=0,cpu=0)
            else:
                (t,c,w),compare_time = timed(reduce_actions,labels(r),table,costs)
            ref = prior[k] if not w else compare(labels(r),t,c)
            sample = measure(labels(r),t,c,k,view,ref)
            rows.extend(dict(s,prepare=elapsed,reduction=compare_time,setup_work=w) for s in sample)
    jsonl(out/"measurements.jsonl.gz",rows)
    jsonl(out/"runtime.jsonl",overhead)
    return dict(records=len(rows),units="ns",repeat=3)


def stats(rows):
    gains = [r["change"] for r in rows if r["change"] is not None]
    return dict(n=len(rows),solved=len(gains),execution_gain=sum(x>0 for x in gains),
                changed_by_bits=sum(r["bits_change"] for r in rows),
                changed_by_time=sum(r["time_change"] for r in rows),
                sensor_saves=sum(r["sensor_saves"] for r in rows),
                winners=dict(Counter(r["routing"]["1"]["oracle"] for r in rows if r["routing"]["1"])),
                wall_median_ns=median(r["timing"]["feedback"] for r in rows),
                longest_path_ms=max((r["span"] for r in rows),default=0))


def run(out):
    check_native(BASE/"timing")
    readings = read_rows(BASE/"timing/measurements.jsonl.gz")
    groups = grouped(readings,lambda s:(s["id"],s["menu"],s["algorithm"]))
    if any(sorted(r["repeat"] for r in v)!=[0,1,2] or min(r["solve"]["wall"] for r in v)<=0
           for v in groups.values()):
        raise ValueError("Bad timing samples")
    rows,changes,pressure = [],[],[]
    for blind,base in ((False,REG),(True,BLIND)):
        check_native(base/"result")
        cases,_,menus,raw = library(blind)
        for r in read_rows(base/"result/policies.jsonl.gz"):
            if r["kind"]!="source":
                continue
            k = r["id"]
            bank,_ = prepare(cases[k],menus,raw)
            table,costs = catalogue(bank,r["width"])
            trials = {s:compare(labels(r),table,costs,w) for s,w in WEIGHTS.items()}
            if dump(trials["standard"])!=dump(r["plans"]["mixed"]):
                raise ValueError("Base price changed")
            vectors = {s:t["feedback"].get("path") for s,t in trials.items()}
            costs_std = trials["standard"]
            medians = {}
            for algo,entry in costs_std.items():
                recs = groups.pop((k,"mixed",algo))
                if any(s["work"]!=entry["work"] for s in recs):
                    raise ValueError("Cost counters changed")
                medians[algo] = median(s["solve"]["wall"] for s in recs)
            f,a = costs_std["fixed"],costs_std["feedback"]
            delta = f["price"]-a["price"] if "price" in f else None
            full = r["plans"]["full"]["feedback"]
            rec = dict(id=k,batch=r["batch"],template=r["template"],change=delta,timing=medians,
                       time_change=vectors["standard"]!=vectors["time"],
                       bits_change=vectors["standard"]!=vectors["bits"],
                       span=vectors["standard"][2] if vectors["standard"] else 0,
                       sensor_saves=delta is not None and a["price"]<full["price"],
                       routing={str(u):choice(r["plans"],u) for u in (1,10,100)},paths=vectors)
            rows.append(rec)
            pressure.append(dict(id=k,trials=trials))
            if delta is None or delta<=0:
                changes.append(rec)
    details = []
    for (k,view,algo),v in groups.items():
        if view not in ("dense","reduced"):
            raise ValueError("Missed mixed case")
        details.append(dict(id=k,view=view,algo=algo,work=v[0]["work"]+v[0]["setup_work"],
                            generation_ns=v[0]["prepare"]["wall"],reduce_ns=v[0]["reduction"]["wall"],
                            solve_ns=median(r["solve"]["wall"] for r in v)))
    jsonl(out/"stress.jsonl.gz",pressure)
    jsonl(out/"routing.jsonl.gz",rows)
    jsonl(out/"no_gain.jsonl.gz",changes)
    jsonl(out/"timing.jsonl",details)
    return {b:stats(rs) for b,rs in grouped(rows,lambda r:r["batch"]).items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument("--capture",action="store_true")
    args,sys.argv[1:]=p.parse_known_args()
    command(capture if args.capture else run,__doc__)
