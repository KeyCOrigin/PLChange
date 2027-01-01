"""Machine-specific timings on prepared trajectory banks. Only the analysis is deterministic."""
from platform import machine,python_version,system
from statistics import median
import sys
from time import perf_counter_ns,process_time_ns

from ..core.data import ROOT,write
from ..verification.compact import fixed
from ..verification.routing import solve
from ..verification.screen import pack
from ..verification.third import fallback
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import allowed
from .exp158 import dataset

BASE=ROOT/"evidence/165-latency"
METHODS=("original_fixed","original_feedback","compact_fixed","bounded")


def capture(out):
    wall,cpu=perf_counter_ns(),process_time_ns()
    panel=list(dataset())
    prep=dict(wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu)
    rows=[]
    for cycle in range(4):
        for i,(r,_,_) in enumerate(panel):
            bank=allowed(r)
            width=r["width"]
            for slot in range(4):
                m=METHODS[(i+cycle+slot)%4]
                pack.cache_clear()
                wall,cpu=perf_counter_ns(),process_time_ns()
                if m=="bounded":
                    p=fallback(bank,width)["plan"]
                elif m=="compact_fixed":
                    p=fixed(bank,width)
                else:
                    method=m.split("_")[1]
                    p=solve(bank,width,[method])[method]
                spent=process_time_ns()-cpu
                elapsed=perf_counter_ns()-wall
                rows.append(dict(id=r["id"],group=r["group"],slot=slot,cycle=cycle,method=m,
                                 cpu_ns=spent,wall_ns=elapsed,work=p["work"],
                                 status=p["status"],price=p.get("price")))
        print("completed sweep",cycle+1,flush=True)
    jsonl(out/"timings.jsonl.gz",rows)
    write(out/"environment.json",dict(arch=machine(),os=system(),python=python_version(),load_and_index=prep,
                                     excludes=["source","simulation","admission","final audit","archive I/O"]))
    return dict(observations=len(rows),cases=len(panel),sweeps=4)


def run(out):
    check_native(BASE/"capture")
    rows=read_rows(BASE/"capture/timings.jsonl.gz")
    per_item=[]
    by_id=grouped(rows,lambda t:t["id"])
    if len(by_id)!=277 or len(rows)!=277*16:
        raise ValueError("Incomplete timing panel")
    for r,_,refs in dataset():
        data=by_id[r["id"]]
        record=dict(id=r["id"],group=r["group"],status=refs["fixed"]["status"])
        for m in METHODS:
            trials=[t for t in data if t["method"]==m]
            if (sorted(t["slot"] for t in trials)!=list(range(4)) or
                    sorted(t["cycle"] for t in trials)!=list(range(4))):
                raise ValueError("Unbalanced order")
            gold=refs["fixed" if m.endswith("fixed") else "feedback"]
            if any(t["price"]!=gold.get("price") or t["status"]!=gold["status"] for t in trials):
                raise ValueError("Timed run drift")
            record[m]={k:median(t[k] for t in trials) for k in ("wall_ns","cpu_ns","work")}
        per_item.append(record)
    jsonl(out/"medians.jsonl.gz",per_item)
    jsonl(out/"slower.jsonl.gz",[t for t in per_item if t["bounded"]["wall_ns"]>t["compact_fixed"]["wall_ns"]])
    def stats(items):
        return {m:dict(total_wall_ms=round(sum(t[m]["wall_ns"] for t in items)/1e6,3),
                       total_cpu_ms=round(sum(t[m]["cpu_ns"] for t in items)/1e6,3),
                       median_us=round(median(t[m]["wall_ns"] for t in items)/1e3,2)) for m in METHODS}
    jsonl(out/"groups.jsonl",[dict(group=g,n=len(v),**stats(v))
                              for g,v in grouped(per_item,lambda t:t["group"]).items()])
    return dict(cases=len(per_item),totals=stats(per_item))


if __name__=="__main__":
    flag="--capture" in sys.argv
    if flag:
        sys.argv.remove("--capture")
    command(capture if flag else run,__doc__)
