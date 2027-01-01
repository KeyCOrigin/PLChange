"""Compare a reconstructed slice to previously compiled, hand-wired native controls."""
from collections import Counter
import sys

from ..core.data import ROOT
from ..networks.capfeed import BASE as OLD,jobs
from ..networks.callgraph import Project
from ..networks.linkage import scan,restrictions
from ..networks.study import traces
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp140 import source_files

BASE=ROOT/"evidence/142-rebuild"


def extract(out):
    results=[dict(project=n,**scan(Project(files))) for n,files in source_files()]
    jsonl(out/"inventory.jsonl.gz",results)
    return dict(projects=len(results),slices=sum(len(r["slices"]) for r in results))


def source():
    check_native(BASE/"extraction")
    items=read_rows(BASE/"extraction/inventory.jsonl.gz")
    target,=[s for r in items if r["project"]=="cap" for s in r["slices"] if s["lines"]==[508,509,512,513]]
    return target


def translate(target,j,gate):
    # Reference inputs are request, validity, pulse. Extractor orders ports by use.
    pos=["caprawdemand","capdistributorpulsevalid","capdistributorpulse"]
    def apply(x):
        if gate and not x&2:
            x&=~1
        return sum(((x>>pos.index(n))&1)<<i for i,n in enumerate(target["names"]))
    return dict(j,signals=[apply(w) for w in j["signals"]])


def run(out):
    target=source()
    check_native(OLD/"capture")
    refs={(r["key"],r["probe"]):r["paths"] for r in read_rows(OLD/"capture/native.jsonl.gz")
          if r["key"] in ("loose","gated")}
    bad,blocked,changed=[],[],[]
    checked=0
    kinds=Counter()
    for job in jobs():
        tag=job["probe"]
        plain=translate(target,job,False)
        actual=translate(target,job,True)
        ok,proof=restrictions(target["context"],plain,[])
        if not ok:
            blocked.append(dict(tag=tag,**proof))
        if ok!=(plain==actual) or not restrictions(target["context"],actual,[])[0]:
            raise ValueError("Projection not consistent with the historical input transformation")
        for i,ts in enumerate(clocks(job["times"])):
            states=[]
            for name,test in (("loose",plain),("gated",actual)):
                truth=refs.pop((name,f"{tag}/{i}"))
                got=traces(target["net"],dict(test,times=ts))
                states.append(got)
                if truth!=got:
                    bad.append(dict(tag=tag,clock=i,mode=name,expected=truth,actual=got))
                checked+=len(truth)
            if states[0]!=states[1]:
                sink=any(any((int(a,16)^int(b,16))&8 for a,b in zip(x,y))
                         for x,y in zip(*states))
                kinds["sink" if sink else "internal_only"]+=1
                changed.append(dict(tag=tag,clock=i,paths=states,sink=sink))
    if refs:
        raise ValueError("Unmatched controls")
    for name,data in (("blocked",blocked),("differences",changed),("failures",bad)):
        jsonl(out/f"{name}.jsonl.gz",data)
    return dict(checked_paths=checked,mismatches=len(bad),blocked=len(blocked),
                jobs=len(list(jobs())),changed_clocks=dict(kinds),constraints=target["context"]["requires"])


if __name__=="__main__":
    flag="--extract" in sys.argv
    if flag:
        sys.argv.remove("--extract")
    command(extract if flag else run,__doc__)
