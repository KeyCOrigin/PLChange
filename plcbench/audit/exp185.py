"""Historical long-run stress with controlled intervention time on the full ten-stage closure."""
import sys

from ..core.data import ROOT,write
from ..networks.native import build_networks
from ..networks.timeline import run
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp172 import control

BASE=ROOT/"evidence/185-phase"
SITES=(1,2,5,8)
PERIODS=(500,1000,2500)


def attempts():
    for dt in PERIODS:
        for cut in range(8,69):
            yield dt,dict(signals=[0]*(cut+8),cut=cut,times=[dt*j for j in range(cut+8)])


def capture(out):
    t=control()
    rows=[]
    with build_networks({"line":t["model"]},flow=True) as (execute,build):
        for dt,j in attempts():
            paths=[execute("line",j["signals"],j["times"],j["cut"],mask) for mask in
                   [0]+[1<<s for s in SITES]]
            rows.append(dict(dt=dt,cut=j["cut"],paths=paths))
    write(out/"build.json",build)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(trials=len(rows),paths=5*len(rows),sites=[t["targets"][i] for i in SITES])


def replay(out):
    check_native(BASE/"capture")
    m=control()["model"]
    errors=[]
    records=[]
    for (dt,j),r in zip(attempts(),read_rows(BASE/"capture/paths.jsonl.gz"),strict=True):
        if dt!=r["dt"] or j["cut"]!=r["cut"]:
            raise ValueError("schedule mismatch")
        for i,p in zip((None,*SITES),r["paths"],strict=True):
            y=run(m,j,i)
            if p!=y:
                errors.append(dict(dt=dt,cut=j["cut"],site=i,observed=p,expected=y))
        full=r["paths"][0]
        for shift,name in ((0,"end"),(10,"event")):
            changed=[s for s,b in zip(SITES,r["paths"][1:],strict=True)
                     if any(((x^y)>>shift)&1023 for x,y in zip(full,b,strict=True))]
            records.append(dict(dt=dt,cut=j["cut"],view=name,changed=changed))
    jsonl(out/"mismatches.jsonl.gz",errors)
    jsonl(out/"influence.jsonl",records)
    jsonl(out/"inactive.jsonl",(r for r in records if not r["changed"]))
    return dict(mismatches=len(errors),influence={name:{str(dt):dict(
        changes=[sum(s in r["changed"] for r in records if r["dt"]==dt and r["view"]==name) for s in SITES],
        multiple=sum(len(r["changed"])>1 for r in records if r["dt"]==dt and r["view"]==name))
        for dt in PERIODS} for name in ("end","event")})


if __name__=="__main__":
    native="--native" in sys.argv
    if native:
        sys.argv.remove("--native")
    command(capture if native else replay,__doc__)
