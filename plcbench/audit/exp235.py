"""Re-test the single feedback-positive controller at declared cadence including its command method."""
import sys
from collections import Counter
from ..core.data import ROOT,read,write
from ..networks.catalog import xml
from ..networks.site import extract
from ..networks.timeline import channel,run
from ..networks.native import build_networks
from ..verification.routing import verify
from ..verification.portfolio import split,decide
from ..chooser import choose
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from . import exp169,exp203,exp205,exp218,exp219,exp229,exp233,exp234

BASE=ROOT/"evidence/235-cadence"


def source(out):
    check_native(exp234.BASE/"cost")
    wins={r["id"] for r in read_rows(exp234.BASE/"cost/selection.jsonl") if r["method"]=="feedback"}
    t,=[r for r in exp169.tasks(exp219.BASE) if r["id"] in wins]
    method,=[s["methods"][0]["method"] for s in read_rows(exp229.BASE/"result/unmodeled.jsonl") if s["id"]==t["id"]]
    project,=[x for r in exp205.inventory(exp219.BASE) if r["repo"]==t["repo"] for x in r["projects"] if x["path"]==t["project"]]
    task,=project["tasks"]
    assert task["us"] and task["us"]%1000==0
    raw=next(fs[t["file"]] for repo,fs,_ in exp203.projects(exp218.BASE) if repo==t["repo"])
    pou,=xml(raw).iter("POU")
    setter,=[n for n in pou.iter("Method") if n.get("Name")==method]
    decl=pou.findtext("Declaration")
    body=pou.findtext("Implementation/ST")
    cmd=setter.findtext("Implementation/ST")
    assert "VAR_INPUT" in setter.findtext("Declaration")
    # Single scalar input, no retained method locals. Limit the projection to this known interface.
    assert "bCloseCmd" in setter.findtext("Declaration")
    prefix="\nVAR_INPUT bCloseCmd:BOOL; write_event:BOOL; END_VAR\n"
    action="\nIF write_event THEN\n"+cmd+"\nEND_IF;\n"
    variants={}
    for name,st in (("manual",body),("before",action+body),("after",body+action)):
        src=(decl+(prefix if name!="manual" else "\n")+st+"\nEND_FUNCTION_BLOCK").encode()
        unit,=extract({"p.st":src})["cases"]
        assert unit["targets"]==t["targets"]
        if name=="manual":
            assert unit["model"]==t["model"]
        variants[name]=dict(model=unit["model"],ports=unit["inputs"])
    write(out/"inputs.json",dict(repo=t["repo"],file=t["file"],task=task,variants=variants))
    return dict(period_us=task["us"],variants=list(variants))


def inputs():
    check_native(BASE/"plan")
    return read(BASE/"plan/inputs.json")


def jobs(data):
    dt=data["task"]["us"]//1000
    for mode,v in data["variants"].items():
        ports=v["ports"]
        for close in (False,True):
            word=(1<<ports.index("hmi_bfermer" if close else "hmi_bouvrir") if mode=="manual" else
                  (1<<ports.index("write_event"))|(int(close)<<ports.index("bclosecmd")))
            for start in (8,16,32,40,*range(43,55),100,400,800,*range(815,832)):
                for delay in (0,6,8):
                    n=start+delay+8
                    yield dict(mode=mode,close=close,start=start,delay=delay,cut=start+delay,
                               times=[i*dt for i in range(n)],signals=[word]+[word if mode=="manual" else 0]*(n-1))


def capture(out):
    data=inputs()
    rows=[]
    nets={k:t["model"] for k,t in data["variants"].items()}
    with build_networks(nets,flow=True) as (execute,meta):
        for j in jobs(data):
            paths=[execute(j["mode"],j["signals"],j["times"],j["cut"],mask) for mask in (0,1,2)]
            rows.append(dict(mode=j["mode"],close=j["close"],start=j["start"],delay=j["delay"],paths=paths))
    write(out/"build.json",meta)
    jsonl(out/"paths.jsonl.gz",rows)
    return dict(jobs=len(rows),paths=len(rows)*3)


def replay(out):
    check_native(BASE/"capture")
    data=inputs()
    paths=read_rows(BASE/"capture/paths.jsonl.gz")
    failures=[]
    for j,r in zip(jobs(data),paths,strict=True):
        assert all(j[k]==r[k] for k in ("mode","close","start","delay"))
        m=data["variants"][r["mode"]]["model"]
        for i,s in enumerate((None,0,1)):
            v=run(m,j,s)
            if v!=r["paths"][i]:
                failures.append(dict(actual=v,site=s,job=j))
    jsonl(out/"failures.jsonl.gz",failures)
    return dict(paths=3*len(paths),failures=len(failures))


def audit(out):
    check_native(BASE/"result")
    assert not read(BASE/"result/summary.json")["failures"]
    raw=read_rows(BASE/"capture/paths.jsonl.gz")
    dt=inputs()["task"]["us"]//1000
    rows=[]
    for modes in (("manual",),("before",),("after",),("before","after")):
        for delta in (6,8):
            for shift in (0,4):
                bank={}
                for (start,close),v in grouped(raw,lambda t:(t["start"],t["close"])).items():
                    groups=[[[channel(p[-16:],shift) for p in t["paths"]] for t in v
                             if t["mode"] in modes and t["delay"]==d] for d in (0,delta)]
                    bank[f"{start}_{int(close)}"]=[dict(cut=8,times=[dt*i for i in range(start+delta-8,start+delta+8)]),groups]
                b=exp233.add_control(bank)
                t,p=choose(b,3)
                verify(b,3,p["hidden"]["plans"])
                for u,x in zip(split(b),p["seen"],strict=True):
                    verify(u,3,x["plans"])
                rows.append(dict(modes=modes,delay=delta,shift=shift,cheap=t,expensive=decide(p,5000),proof=p))
    jsonl(out/"plans.jsonl.gz",rows)
    return {k:Counter(r[k].get("method","unresolved") for r in rows) for k in ("cheap","expensive")}


if __name__=="__main__":
    modes={"--source":source,"--native":capture,"--audit":audit}
    flag=next((k for k in modes if k in sys.argv),None)
    if flag:
        sys.argv.remove(flag)
    command(modes.get(flag,replay),__doc__)
