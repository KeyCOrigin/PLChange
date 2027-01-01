"""Cross-check the caller against closed-form TON events before reporting the port interventions."""
from ..core.data import ROOT
from ..networks.timeline import run
from .common import command,jsonl,read_rows,grouped
from . import exp244,exp245,exp246,exp249,exp251,exp261,exp262
from .exp97 import check_native

BASE=ROOT/"evidence/263-reachability"


def signal(t,step,word,dt):
    value=0
    for i,b in enumerate(t["bindings"]):
        x=b["initial"]
        if b["port"] in t["inputs"]:
            x=(word>>t["inputs"].index(b["port"]))&1
        elif b["kind"]=="toggle":
            first=(b["preset"]+dt-1)//dt
            x^=((step+2)//(first+2))&1
        value|=x<<i
    return value


def analyze(out):
    check_native(exp251.BASE/"result")
    models={t["id"]:t for t in exp244.cases(exp249.BASE)}
    variants={t["id"]:t for t in exp244.cases(exp261.BASE)}
    original={(t["id"],t["hold"]):t for t in read_rows(exp251.BASE/"result/routes.jsonl.gz")}
    rows=[]
    checks=[]
    for info,b in exp246.banks(exp261.BASE,exp262.BASE):
        t=variants[info["id"]]
        if t["mode"]!="timed":
            m=models[t["origin"]]["model"]
            for a in exp245.actions(t):
                j=exp245.job(t,a)
                words=[signal(t,i,v,info["dt"]) for i,v in enumerate(j["signals"])]
                for site in exp245.sites(t):
                    y=run(t["model"],j,site)
                    z=run(m,dict(j,signals=words),site)
                    checks.append(dict(id=t["id"],reset=site,action=a,match=all((l&3)==(r&3)
                                  for l,r in zip(y,z,strict=True))))
        for hold in (1,3):
            v=exp246.judge(exp246.encode(b,hold))
            old=original[t["origin"],hold]
            rows.append(dict(info,hold=hold,mode=t["mode"],origin=t["origin"],old=old["decision"],**v))
    assert len(rows)==2*len(variants)
    jsonl(out/"controls.jsonl.gz",checks)
    jsonl(out/"policies.jsonl.gz",rows)
    jsonl(out/"lost.jsonl",[{k:t[k] for k in ("origin","mode","hold","old","decision")} for t in rows
          if t["old"]["status"]=="planned" and t["decision"]["status"]!="planned"])
    return dict(cross_checks=len(checks),errors=sum(not t["match"] for t in checks),
                cases=[dict(mode=t["mode"],id=t["origin"],dt=t["dt"],ports=t["ports"],
                       old=t["old"].get("method","unresolved"),new=t["decision"].get("method","unresolved"),
                       cost=t["decision"].get("price"),fixed_pair=t["proof"]["hidden"]["plans"]["fixed"].get("pair"))
                       for t in rows if t["hold"]==3])


if __name__=="__main__":
    command(analyze,__doc__)
