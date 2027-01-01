"""Dense delay sweep on one historical controller. Share exact zero-origin prefixes at equal cuts."""
from collections import Counter
import sys
from ..core.data import ROOT,read,write
from ..networks.native import build_networks
from ..networks.timeline import run
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp235,exp233,exp236

BASE=ROOT/"evidence/257-phase"
STARTS=(8,16,32,*range(36,56),100,400,*range(788,835))
DELAYS=range(17)


def jobs(data):
    dt=data["task"]["us"]//1000
    for name,w in data["variants"].items():
        ports=w["ports"]
        for close in (False,True):
            word=(1<<ports.index("hmi_bfermer" if close else "hmi_bouvrir") if name=="manual" else
                  (1<<ports.index("write_event"))|(int(close)<<ports.index("bclosecmd")))
            for cut in sorted({i+d for i in STARTS for d in DELAYS}):
                job=dict(cut=cut,times=[i*dt for i in range(cut+8)],
                         signals=[word]+[word if name=="manual" else 0]*(cut+7))
                yield dict(mode=name,close=close,cut=cut),job


def native(out):
    data=exp235.inputs()
    rows=[]
    with build_networks({k:v["model"] for k,v in data["variants"].items()},flow=True) as (execute,meta):
        for spec,j in jobs(data):
            paths=[execute(spec["mode"],j["signals"],j["times"],j["cut"],mask) for mask in (0,1,2)]
            rows.append(dict(spec,paths=paths))
    write(out/"compiler.json",meta)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(runs=3*len(rows),simulated_scans=sum((r["cut"]+8)*3 for r in rows))


def audit(out):
    check_native(BASE/"capture")
    items=read_rows(BASE/"capture/paths.jsonl.gz")
    data=exp235.inputs()
    failures=[]
    for (spec,j),t in zip(jobs(data),items,strict=True):
        assert all(t[k]==v for k,v in spec.items())
        for k,v in zip((None,0,1),t["paths"],strict=True):
            trial=run(data["variants"][t["mode"]]["model"],j,k)
            if trial!=v:
                failures.append(dict(spec,reset=k,expected=v,actual=trial))
    jsonl(out/"failures.jsonl.gz",failures)
    return dict(replays=len(items)*3,failures=len(failures),delays=len(DELAYS),starts=len(STARTS))


def banks(length=3):
    check_native(BASE/"capture")
    check_native(BASE/"result")
    assert not read(BASE/"result/summary.json")["failures"]
    records={(t["mode"],t["close"],t["cut"]):t["paths"] for t in read_rows(BASE/"capture/paths.jsonl.gz")}
    dt=exp235.inputs()["task"]["us"]//1000
    for modes in (("manual",),("before","after")):
        family="manual" if len(modes)==1 else "uncertain_order"
        for d in DELAYS:
            b={}
            for start in STARTS:
                job=dict(cut=8,times=[dt*i for i in range(start+d-8,start+d+8)])
                for close in (False,True):
                    groups=[[[exp236.latch(p,length) for p in records[name,close,start+lag]] for name in modes]
                            for lag in (0,d)]
                    b[f"{start}_{int(close)}"]=[job,groups]
            yield dict(mode=family,delay=d,hold=length),exp233.add_control(b)


if __name__=="__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        command(native,__doc__)
    else:
        command(audit,__doc__)
