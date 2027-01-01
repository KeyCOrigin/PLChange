"""Capture all clock/reset paths. Quarantine a whole slice on mismatch or build failure."""
from collections import Counter
import re
from subprocess import CalledProcessError
import sys

from ..core.data import ROOT
from ..networks.native import build_networks
from ..networks.timeline import run,channel
from ..networks.trials import actions
from ..verification.retest import clocks
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp171,exp173

BASE=ROOT/"evidence/174-waveforms"


def capture(out,source):
    exp173.verify()
    models={t["key"]:t["model"] for t in exp169.tasks(source)}
    paths=[]
    builds=[]
    bad=[]

    def compile_group(keys):
        try:
            with build_networks({k:models[k] for k in keys},flow=True) as (execute,meta):
                builds.append(dict(meta,keys=keys))
                for key in keys:
                    model=models[key]
                    n=len(model["stages"])+int(model["register"] is not None)
                    for j in actions(model):
                        for c,ts in enumerate(clocks(j["times"])):
                            a=[execute(key,j["signals"],ts,8,mask) for mask in [0]+[1<<k for k in range(n)]]
                            paths.append(dict(key=key,tag=j["probe"],clock=c,paths=a))
        except CalledProcessError as exc:
            if len(keys)>1:
                for key in keys:
                    compile_group([key])
            else:
                detail=re.sub(r"/\S*/(network.st|runtime.c)",r"\1",exc.output.decode(errors="replace"))
                bad.append(dict(key=keys[0],error=detail[:1400]))

    keys=sorted(models)
    for i in range(0,len(keys),8):
        compile_group(keys[i:i+8])
    jsonl(out/"builds.jsonl",builds)
    jsonl(out/"rejected.jsonl",bad)
    jsonl(out/"paths.jsonl.gz",paths)
    return dict(models=len(keys),rejected=len(bad),paths=sum(len(p["paths"]) for p in paths))


def audit_one(t,values,failures,ablations):
    m=t["model"]
    w=len(t["targets"])
    stats=Counter()
    sig=set()
    fired=0
    seen=0
    changed=0
    for j in actions(m):
        for c,times in enumerate(clocks(j["times"])):
            row=next(values)
            if (j["probe"],c)!=(row["tag"],row["clock"]):
                raise ValueError("clock order")
            job=dict(j,times=times)
            for i,a in enumerate(row["paths"]):
                try:
                    b=run(m,job,i-1 if i else None)
                except ValueError as e:
                    b=str(e)
                if b!=a:
                    failures.append(dict(id=t["id"],tag=j["probe"],clock=c,reset=i-1,native=a,python=b))
                stats["paths"]+=1
                if c or i:
                    continue
                sig.add(tuple(a))
                for v in a:
                    q,high,repeat=(v&1023,(v>>10)&1023,v>>30) if w>4 else (v&15,(v>>4)&15,v>>20)
                    fired|=high
                    seen|=q
                    stats["repeat_scans"]+=int(bool(repeat))
                    stats["hidden_events"]+=(high&~q).bit_count()
                    stats["held_high"]+=(q&~high).bit_count()
                for mode in ("once","cold_registers","old_q"):
                    try:
                        alt=run(m,j,variant=mode)
                    except ValueError as e:
                        alt=str(e)
                    mask=(1<<(20 if w>4 else 8))-1
                    if isinstance(alt,str) or any((x^y)&mask for x,y in zip(a,alt,strict=True)):
                        stats[mode]+=1
                        ablations.append(dict(id=t["id"],tag=j["probe"],mode=mode,expected=a,observed=alt))
            if len(row["paths"])!=w+1:
                raise ValueError("missing reset")
            if c==0:
                nominal=row["paths"]
                stats["actions"]+=1
            else:
                changed+=int(nominal!=row["paths"])
    if next(values,None) is not None:
        raise ValueError("extra result")
    return dict(stats=stats,end_mask=seen,event_mask=fired,clock_changes=changed,distinct=len(sig))


def audit(out,base,source):
    check_native(base/"capture")
    rows=read_rows(base/"capture/paths.jsonl.gz")
    by_key=grouped(rows,lambda r:r["key"])
    rejected={r["key"] for r in read_rows(base/"capture/rejected.jsonl")}
    result=[]
    failures=[]
    mutations=[]
    for t in exp169.tasks(source):
        k=t["key"]
        r=dict(id=t["id"],key=k,repo=t["repo"],unit=t["unit"],group=t["cohort"])
        if k in rejected:
            result.append(dict(r,status="compile"))
            continue
        n=len(failures)
        stats=audit_one(t,iter(by_key[k]),failures,mutations)
        status="agreed" if n==len(failures) else "quarantined"
        result.append(dict(r,status=status,**stats))
    jsonl(out/"cases.jsonl",result)
    jsonl(out/"mismatches.jsonl.gz",failures)
    jsonl(out/"mutations.jsonl.gz",mutations)
    jsonl(out/"inactive.jsonl",(r for r in result if not r.get("event_mask")))
    return dict(counts=dict(Counter(r["status"] for r in result)),mismatches=len(failures),
                inactive=sum(not r.get("event_mask") for r in result),
                sensitive={k:sum(bool(r.get("stats",{}).get(k)) for r in result)
                           for k in ("once","old_q","cold_registers","hidden_events","held_high")},
                clock_sensitive=sum(bool(r.get("clock_changes")) for r in result))


def main(base,source):
    native="--native" in sys.argv
    if native:
        sys.argv.remove("--native")
    command(lambda out:capture(out,source) if native else audit(out,base,source),__doc__)


if __name__=="__main__":
    main(BASE,exp171.BASE)
