"""Historical station. Compare CASE emission against a separate absolute-clock state machine."""
from collections import Counter
from itertools import product
from random import Random
import sys

from ..core.data import ROOT,read,write
from ..networks.callgraph import Project
from ..networks.intake import git_id
from ..networks.native import build_networks
from ..networks.station import chart,reference,TIMERS
from ..verification.retest import clocks
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp139 import selection
from .exp146 import cache

BASE=ROOT/"evidence/155-station"
REPO="Huaiyue-sy/industrial-data-collection"
PERIODS=(20,125,166,167,200,250,333,334,500,625,714,715,833,834,999,1000,1001,
         1249,1250,1251,1667,2500,5000,30000,37500,42857,42858,50000,60000,75000,100000)


def extract(out):
    files={}
    for row in selection():
        if row["repo"]==REPO:
            raw=(cache()/row["blob"]).read_bytes()
            if git_id(raw)!=row["blob"]:
                raise ValueError("Changed station source")
            files[row["path"]]=raw
    p=Project(files)
    unit,=p.defs["fb_stationcontrol"]
    spec=chart(unit)
    entries=[r for r in p.timers() if r["unit"]==unit.name and r["ms"] is not None]
    bindings={}
    for r in entries:
        name=r["route"][0]["instance"]
        port=bindings.setdefault(name,{})
        if r["name"] in port:
            raise ValueError("Competing PT")
        port[r["name"]]=r["ms"]
    inst={key:[t[n] for n in TIMERS] for key,t in bindings.items()}
    if len(inst)!=2 or list(inst.values())!=[[300000,5000,1000]]*2:
        raise ValueError("Source control mismatch")
    write(out/"chart.json",spec)
    jsonl(out/"bindings.jsonl",entries)
    return dict(repo=REPO,instances=inst,instructions=len(spec["nodes"]))


def setup():
    check_native(BASE/"extraction")
    spec=read(BASE/"extraction/chart.json")
    pt=next(iter(read(BASE/"extraction/summary.json")["instances"].values()))
    return spec,dict(source=pt,plus=[pt[0],pt[1]+1,pt[2]],long=[pt[0],pt[1],10000],
                     compressed=[5000,5000,1000])


def jobs():
    patterns={"none":[1]*16,"loaded":[3]*16,"idle":[0]*16,
              "late":[1]*9+[3]*7,"leave":[3]*10+[1]*6,"stop":[3]*7+[7]+[0]+[3]*7,
              "pause":[3]*6+[0]*2+[3]*8,"arrive":[1]*4+[3]*12,"release":[3]*12+[1]*4}
    rng=Random(155)
    for j in range(4):
        patterns["random"+str(j)]=[rng.choice((1,3,3,3,3,7,0)) for _ in range(16)]
    for dt,key in product(PERIODS,patterns):
        yield dict(probe=f"{dt}-{key}",cut=8,signals=patterns[key],times=[dt*i for i in range(16)])


def native(out):
    spec,values=setup()
    nets={k:dict(ports=3,blocks=[["ton",x,["literal",0]] for x in pt]) for k,pt in values.items()}
    rows=[]
    with build_networks(nets,statechart=spec) as (execute,build):
        for k in values:
            for j in jobs():
                for i,times in enumerate(clocks(j["times"])):
                    paths=[execute(k,j["signals"],times,8,m) for m in (0,1,2,4)]
                    rows.append(dict(version=k,tag=j["probe"],clock=i,paths=paths))
    write(out/"build.json",build)
    jsonl(out/"native.jsonl.gz",rows)
    return dict(trials=len(rows),paths=len(rows)*4)


def run(out):
    check_native(BASE/"capture")
    _,values=setup()
    raw=read_rows(BASE/"capture/native.jsonl.gz")
    table={(r["version"],r["tag"],r["clock"]):r["paths"] for r in raw}
    if len(raw)!=len(table):
        raise ValueError("Duplicate experiment")
    counts={k:Counter() for k in values}
    failures,events=[],[]
    for k,pt in values.items():
        tally=counts[k]
        for j in jobs():
            for i,times in enumerate(clocks(j["times"])):
                tag=j["probe"]
                paths=table.pop((k,tag,i))
                for m,path in zip((None,0,1,2),paths,strict=True):
                    ref,pulses=reference(times,j["signals"],pt,m)
                    tally["paths"]+=1
                    if path!=ref:
                        failures.append(dict(tag=tag,mode=k,clock=i,reset=m,native=path,reference=ref))
                    if pulses:
                        events.append(dict(version=k,tag=tag,clock=i,reset=m,pulses=pulses,path=path))
                    for scan,stage in pulses:
                        tally[f"expiry_{stage}"]+=1
                        if not int(path[scan],16)&8:
                            tally[f"invisible_{stage}"]+=1
                for m,path in enumerate(paths[1:]):
                    changes=[int(x,16)^int(y,16) for x,y in zip(path[8:],paths[0][8:],strict=True)]
                    if any(v&7 for v in changes):
                        tally[f"changes_{m}"]+=1
                        if not any(v&8 for v in changes):
                            tally[f"q_miss_{m}"]+=1
    if table:
        raise ValueError("Unmatched runs")
    jsonl(out/"failures.jsonl.gz",failures)
    jsonl(out/"events.jsonl.gz",events)
    return dict(mismatches=len(failures),modes=counts)


if __name__=="__main__":
    mode={"--extract":extract,"--native":native}
    op=mode.get(sys.argv[1],run)
    if op is not run:
        sys.argv.pop(1)
    command(op,__doc__)
