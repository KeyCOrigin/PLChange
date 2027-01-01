"""Calibrate an automatically extracted CASE against archived station and independent pulses."""
from collections import Counter
import sys

from ..core.data import ROOT,write
from ..networks.native import build_networks
from ..networks.station import reference
from ..networks.timeline import run,channel
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp155,exp169

BASE=ROOT/"evidence/170-calibration"
ORDER=[1,0,2]


def unit():
    t,=[t for t in exp169.tasks() if t["repo"]==exp155.REPO and t["unit"]=="fb_stationcontrol"]
    assert t["inputs"]==["bactivate","bemergencystop","bproductpresent"]
    assert t["targets"]==["tonprocesstimer.q","tonwaittimeout.q","toncompletedelay.q"]
    return t["model"]


def feed(j,times):
    return dict(j,times=times,signals=[(x&1)+((x&2)<<1)+((x&4)>>1) for x in j["signals"]])


def capture(out):
    rows=[]
    with build_networks({"auto":unit()},flow=True) as (execute,build):
        for j in exp155.jobs():
            for c,times in enumerate(clocks(j["times"])):
                obs=[execute("auto",feed(j,times)["signals"],times,8,m) for m in (0,2,1,4)]
                rows.append(dict(tag=j["probe"],clock=c,obs=obs))
    write(out/"build.json",build)
    jsonl(out/"native.jsonl.gz",rows)
    return dict(trajectories=len(rows)*4)


def audit(out):
    check_native(BASE/"capture")
    check_native(exp155.BASE/"capture")
    m=unit()
    pt=exp155.setup()[1]["source"]
    rows=read_rows(BASE/"capture/native.jsonl.gz")
    old={(r["tag"],r["clock"]):r["paths"] for r in read_rows(exp155.BASE/"capture/native.jsonl.gz")
         if r["version"]=="source"}
    jobs={j["probe"]:j for j in exp155.jobs()}
    stats=Counter()
    failures=[]
    examples=[]
    for r in rows:
        tag,c=r["tag"],r["clock"]
        j=jobs[tag]
        times=list(clocks(j["times"]))[c]
        new=feed(j,times)
        for reset,path,a in zip([None,0,1,2],old.pop((tag,c)),r["obs"],strict=True):
            b=run(m,new,None if reset is None else ORDER[reset])
            ref,pulses=reference(times,j["signals"],pt,reset)
            seen=[[s,k] for s,v in enumerate(a) for k,i in enumerate(ORDER) if (v>>(4+i))&1]
            historical=[bool(int(v,16)&8) for v in path]
            visible=[bool(x&15) for x in a]
            stats["runs"]+=1
            stats["pulses"]+=len(seen)
            stats["hidden"]+=sum(not visible[s] for s,k in seen)
            stats["repeat_scans"]+=sum(x>>20!=0 for x in a)
            if a!=b or ref!=path or pulses!=seen or visible!=historical:
                failures.append(dict(tag=tag,clock=c,reset=reset,mat=a,python=b,
                                     archived=path,old=ref,expected=pulses,new=seen))
            if not c and reset is None:
                for mode in ("cold_registers","once","old_q"):
                    alt=run(m,new,variant=mode)
                    if any((x^y)&255 for x,y in zip(a,alt,strict=True)):
                        stats[mode]+=1
                        examples.append(dict(tag=tag,mode=mode,baseline=a,variant=alt))
    if old:
        raise ValueError("Missing station runs")
    jsonl(out/"mismatches.jsonl.gz",failures)
    jsonl(out/"mutants.jsonl.gz",examples)
    return dict(mismatches=len(failures),counts=stats,nominal=len(jobs))


if __name__=="__main__":
    native="--native" in sys.argv
    if native:
        sys.argv.remove("--native")
    command(capture if native else audit,__doc__)
