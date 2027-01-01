"""Real release calendars plus hand-checkable two-task phase and ordering perturbations."""
from collections import Counter
from itertools import product
import sys
from ..core.data import ROOT
from ..networks.dispatch import projects,compose,job,build
from . import exp203,dual
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native

BASE=ROOT/"evidence/208-calendar"


def collect(out,source):
    rows=[dict(repo=repo,**r) for repo,fs,_ in exp203.projects(source) for r in projects(fs)]
    jsonl(out/"schedules.jsonl.gz",rows)
    return dict(projects=len({(r["repo"],r["project"]) for r in rows}),
                cases=Counter(r["status"] for r in rows),
                simultaneous=sum(len(r.get("gates",{}))>1 for r in rows))


def pair(a,b,reverse=False):
    files={"g.gvl":b"VAR_GLOBAL ok:BOOL; END_VAR",
           "p.st":b"PROGRAM P VAR a:TON; END_VAR a(IN:=TRUE,PT:=T#13ms); g.ok:=a.Q; END_PROGRAM",
           "q.st":b"PROGRAM Q VAR b:TON; END_VAR b(IN:=g.ok,PT:=T#17ms); END_PROGRAM"}
    p,_=build(files)
    tasks=[dict(priority=i+1,us=dt*1000,roots=[name]) for i,(name,dt) in enumerate(zip("pq",[a,b]))]
    t,=[t for t in compose(p,files,tasks,reverse=reverse) if t.get("sink")=="q.b.q"]
    return t


def grid(base=BASE):
    check_native(base/"source")
    for i,t in enumerate(read_rows(base/"source/schedules.jsonl.gz")):
        if t["status"]!="eligible":
            continue
        for word in (0,1023):
            yield dict(origin="repository",repo=t["repo"],sink=t["sink"],index=i,word=word,
                       model=t["model"],job=job(t,256,word=word))
    if base==BASE:
        for a,b in product((2,5,10,20),repeat=2):
            for variant in ("ordered","reverse","every_tick","shift"):
                t=pair(a,b,variant=="reverse")
                phase=t["base_ms"]%b if variant=="shift" else 0
                yield dict(origin="control",a=a,b=b,variant=variant,model=t["model"],
                           sink=t["targets"].index("q.b.q"),
                           job=job(t,128,offsets={"@release2":phase},all_due=variant=="every_tick"))


def score(out,rows):
    tests=[]
    for r in rows:
        if r["origin"]!="control":
            continue
        a,b=r["a"],r["b"]
        dt=r["job"]["times"][1]
        if r["variant"]=="every_tick":
            a=b=dt
        off=dt%b if r["variant"]=="shift" else 0
        first=-(-13//a)*a+int(r["variant"]=="reverse")
        expected=off+(-(-(first-off)//b)-(-17//b))*b
        actual=next((t for t,v in zip(r["job"]["times"],r["python"]) if v>>r["sink"]&1),None)
        assert expected==actual,(r["variant"],a,b,actual,expected)
        tests.append(dict(a=r["a"],b=r["b"],variant=r["variant"],first=actual))
    jsonl(out/"first.jsonl",tests)
    shifts=Counter()
    for pair,group in grouped(tests,lambda r:(r["a"],r["b"])).items():
        ref=next((r["first"] for r in group if r["variant"]=="ordered"),None)
        shifts.update(r["variant"] for r in group if ref is not None and r["first"]!=ref)
    return dict(analytic=len(tests),changed=shifts,repository=len(rows)-len(tests))


def main(base,source):
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:collect(out,source),__doc__)
    else:
        dual.main(base,lambda:grid(base),score)


if __name__=="__main__":
    main(BASE,exp203.BASE)
