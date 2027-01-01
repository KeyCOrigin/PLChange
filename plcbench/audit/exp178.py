"""Frozen one-pass archive of the seventh batch. Account for every missing or unsupported file."""
from collections import Counter
import os
from pathlib import Path
import sys

from ..core.data import ROOT,sha,write,read
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native
from . import exp167,exp169,exp173,exp177

BASE=ROOT/"evidence/178-blind"


def policy():
    paths=["plcbench/audit/exp"+k+".py" for k in ("174","175","176","176b","177","178","179","180","181")]
    paths+=["plcbench/networks/trials.py","plcbench/probes/forecast.py","plcbench/probes/propose_local.py"]
    modules=("__init__ bounded campaign compact latent preview priced retest routing screen strategy third").split()
    paths.extend("plcbench/verification/"+name+".py" for name in modules)
    return {path:sha((ROOT/path).read_bytes()) for path in sorted(paths)}


def collect(out):
    exp173.verify()
    check_native(exp177.BASE/"plan")
    if policy()!=read(exp177.BASE/"policy.json"):
        raise ValueError("Changed blind pipeline")
    records=exp177.selection()
    cache=Path(os.environ["PLC_SEVENTH"])
    inputs=[]
    log=[]
    for repo,rows in grouped(records,lambda r:r["repo"]).items():
        fs=exp167.files(rows,cache)
        for r in rows:
            log.append(dict(r,available=r["path"] in fs))
        inputs.append(("178",repo,fs))
    jsonl(out/"availability.jsonl.gz",log)
    return dict(exp169.inventory(out,inputs,extended=True),selected=len(records),
                missing=sum(not r["available"] for r in log))


def summarize(out):
    check_native(BASE/"source")
    raw=read_rows(BASE/"source/inventory.jsonl.gz")
    old={t["key"] for t in exp169.tasks(ROOT/"evidence/171-extended")}
    tally=Counter()
    for r in raw:
        tally["source"]+=int(bool(r["sources"]))
        tally["units"]+=int(any(s["units"] for s in r["sources"]))
        tally["typed_calls"]+=int(bool(r["cases"] or r["rejected"]))
        tally["candidate"]+=int(bool(r["cases"]))
        tally["new_projection"]+=int(any(t["key"] not in old for t in r["cases"]))
    result=exp169.summarize(out,BASE,extended=True)
    return dict(result,repo_stages=tally,unsupported_files=sum(
        "error" in s for r in raw for s in r["sources"]),
        failures=Counter(s["status"] for r in raw for s in r["rejected"]))


if __name__=="__main__":
    if "--seal" in sys.argv:
        path=exp177.BASE/"policy.json"
        if path.exists():
            raise ValueError("Policy already sealed")
        write(path,policy())
    elif "--source" in sys.argv:
        sys.argv.remove("--source")
        command(collect,__doc__)
    else:
        command(summarize,__doc__)
