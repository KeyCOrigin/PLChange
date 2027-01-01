"""Delayed physical reset relative to the nominal request. Controlled simulation, post-hoc only."""
from collections import Counter
import sys
from ..core.data import ROOT,read,write
from ..networks.timeline import run,channel
from ..networks.native import build_networks
from ..networks.trials import actions
from ..chooser import choose
from ..verification.portfolio import decide,optimize
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp219,exp220,exp233

BASE=ROOT/"evidence/234-delayed"
DELAYS=(1,2,3,4,6,8)


def tasks():
    check_native(exp220.BASE/"result")
    assert read(exp220.BASE/"result/summary.json")["mismatches"]==0
    return exp169.tasks(exp219.BASE)


def jobs(t):
    for j in actions(t["model"]):
        dt=j["times"][1]
        for lag in (0,*DELAYS):
            yield dict(tag=j["probe"],dt=dt,lag=lag,cut=8+lag,
                       times=[i*dt for i in range(16+lag)],signals=j["signals"]+[j["signals"][-1]]*lag)


def capture(out):
    rows=[]
    nets={t["id"]:t["model"] for t in tasks()}
    with build_networks(nets,flow=True) as (execute,meta):
        for t in tasks():
            for j in jobs(t):
                a=[execute(t["id"],j["signals"],j["times"],j["cut"],mask) for mask in (0,1,2)]
                rows.append(dict(id=t["id"],job=j,paths=a))
    write(out/"build.json",meta)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(paths=3*len(rows))


def replay(out):
    check_native(BASE/"capture")
    raw=iter(read_rows(BASE/"capture/paths.jsonl.gz"))
    errors=[]
    n=0
    for t in tasks():
        for j in jobs(t):
            r=next(raw)
            assert j==r["job"] and t["id"]==r["id"]
            for i,k in enumerate((None,0,1)):
                trace=run(t["model"],j,k)
                if trace!=r["paths"][i]:
                    errors.append(dict(id=t["id"],job=j,site=k,actual=trace))
                n+=1
    assert not next(raw,None)
    jsonl(out/"mismatches.jsonl.gz",errors)
    return dict(n=n,errors=len(errors))


def experiments():
    check_native(BASE/"capture")
    check_native(BASE/"result")
    assert not read(BASE/"result/summary.json")["errors"]
    data=grouped(read_rows(BASE/"capture/paths.jsonl.gz"),lambda r:r["id"])
    for t in tasks():
        groups=grouped(data[t["id"]],lambda r:r["job"]["tag"])
        for shift,view in ((0,"end"),(4,"event")):
            for dt in DELAYS:
                bank={}
                for tag,group in groups.items():
                    phases={r["job"]["lag"]:r for r in group}
                    j=phases[dt]["job"]
                    paths=[[channel(p[-16:],shift) for p in phases[d]["paths"]] for d in (0,dt)]
                    bank[tag]=[dict(times=j["times"][-16:],cut=8),[[r] for r in paths]]
                for control in (True,False):
                    yield dict(id=t["id"],unit=t["unit"],delay=dt,view=view,healthy=control),(
                        exp233.add_control(bank) if control else bank),2+int(control)


def audit(out):
    rows=[]
    proofs=[]
    for m,b,w in experiments():
        v,p=choose(b,w)
        full,_=optimize(b,w,prune=False)
        if any(v.get(k)!=full.get(k) for k in ("method","price","status")):
            raise ValueError("bad frontier")
        proofs.append(dict(meta=m,proof=p))
        for price in (20,1000,5000):
            t=decide(p,price)
            rows.append(dict(m,fee=price,method=t.get("method","unresolved"),price=t.get("price"),
                             fixed=p["hidden"]["plans"]["fixed"].get("price"),
                             adaptive=p["hidden"]["plans"].get("feedback",{}).get("price"),
                             rounds=t.get("rounds",0)))
    jsonl(out/"policies.jsonl.gz",proofs)
    jsonl(out/"selection.jsonl",rows)
    jsonl(out/"failures.jsonl",(r for r in rows if r["method"]=="unresolved"))
    return {k:dict(n=len(v),methods=Counter(r["method"] for r in v),multi=sum(r["rounds"]>1 for r in v),
                   feedback_cheaper=sum(r["adaptive"] is not None and r["adaptive"]<r["fixed"] for r in v))
            for k,v in grouped(rows,lambda r:str(r["healthy"])+"."+str(r["fee"])).items()}


if __name__=="__main__":
    flag=next((k for k in ("--native","--audit") if k in sys.argv),None)
    if flag:
        sys.argv.remove(flag)
    command({"--native":capture,"--audit":audit,None:replay}[flag],__doc__)
