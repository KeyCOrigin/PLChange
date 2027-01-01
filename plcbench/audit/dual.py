"""Run a fixed experimental grid in the independent IEC runtime, replay all jobs in Python."""
from collections import Counter
import sys
from subprocess import CalledProcessError
from ..networks.native import build_networks
from ..networks.timeline import run
from ..networks.chains import signature
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native


def capture(out,grid):
    records=[]
    builds=[]
    def build(groups):
        try:
            with build_networks({k:v[0]["model"] for k,v in groups.items()},flow=True) as (execute,meta):
                builds.append(dict(meta,keys=list(groups)))
                for k,items in groups.items():
                    for r in items:
                        j=r["job"]
                        trace=execute(k,j["signals"],j["times"],j["cut"],0)
                        records.append(dict(id=signature(r),key=k,trace=trace))
        except CalledProcessError as exc:
            if len(groups)>1:
                for k,v in groups.items():
                    build({k:v})
            else:
                records.extend(dict(id=signature(r),key=k,error=exc.returncode) for k,v in groups.items() for r in v)
    all_models=list(grouped(grid,lambda r:signature(r["model"])).items())
    for i in range(0,len(all_models),8):
        build(dict(all_models[i:i+8]))
    jsonl(out/"builds.jsonl",builds)
    jsonl(out/"paths.jsonl.gz",records)
    return dict(models=len(all_models),runs=len(records),failed=sum("error" in r for r in records))


def replay(out,base,grid,score):
    check_native(base/"capture")
    data=read_rows(base/"capture/paths.jsonl.gz")
    lookup={r["id"]:r for r in data}
    if len(data)!=len(lookup):
        raise ValueError("duplicate job")
    rows=[]
    for r in grid:
        t=lookup.pop(signature(r))
        try:
            x=run(r["model"],r["job"])
        except ValueError as exc:
            x=str(exc)
        status="compile" if "error" in t else "agreed" if x==t["trace"] else "mismatch"
        rows.append(dict(r,python=x,status=status))
    if lookup:
        raise ValueError("unused captures")
    ok=[r for r in rows if r["status"]=="agreed"]
    jsonl(out/"jobs.jsonl.gz",rows)
    jsonl(out/"failures.jsonl.gz",(r for r in rows if r["status"]!="agreed"))
    return dict(counts=Counter(r["status"] for r in rows),**score(out,ok))


def main(base,grid,score):
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        command(lambda out:capture(out,grid()),__doc__)
    else:
        command(lambda out:replay(out,base,grid(),score),__doc__)
