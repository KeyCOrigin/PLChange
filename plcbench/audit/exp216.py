"""Automatic recurrent-clear and hidden-pulse screen. Demand a reachable enable and paired ablation."""
from copy import deepcopy
from collections import Counter
import sys
from ..core.data import ROOT
from ..networks.scanproof import clears,explore
from ..networks.trials import actions
from ..networks.timeline import run
from . import exp205,dual
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native

BASE=ROOT/"evidence/216-screen"


def scan(out,source):
    results=[]
    for r in exp205.inventory(source):
        for t in r["cases"]+r["controls"]:
            m=t["model"]
            ids=[s for s in clears(m) if s["calls"]>1]
            info=dict(repo=r["repo"],file=t["file"],unit=t["unit"],key=t["key"],targets=t["targets"],
                      cohort=t["cohort"],repeated=t["repeated"],certificates=ids)
            if not t["repeated"]:
                results.append(dict(info,status="no_repeats"))
                continue
            try:
                pulse=None
                for j in actions(m):
                    trace,log=run(m,j,record=True)
                    pulse=next((dict(job=j,entry=v) for v in log if v["high"]&~v["q"] and
                                any(x>1 for x in v["visits"])),None)
                    if pulse:
                        break
                prefixes=explore(t,steps=24,budget=32)["signals"][:48] if ids else []
                results.append(dict(info,pulse=pulse,model=m,sites=t["sites"],prefixes=prefixes,status="checked"))
            except ValueError as exc:
                results.append(dict(info,status=str(exc)))
    jsonl(out/"screen.jsonl.gz",results)
    return dict(n=len(results),status=Counter(t["status"] for t in results),
                hidden=sum(bool(t.get("pulse")) for t in results),clears=sum(len(t["certificates"]) for t in results))


def grid(base):
    check_native(base/"plan")
    for i,t in enumerate(read_rows(base/"plan/screen.jsonl.gz")):
        if t.get("pulse"):
            yield dict(idx=i,repo=t["repo"],mode="hidden",model=t["model"],job=t["pulse"]["job"])
        for c in t["certificates"]:
            if not t.get("prefixes"):
                continue
            alt=deepcopy(t["model"])
            alt["ops"].pop(c["position"])
            for k,x in enumerate(t["prefixes"]):
                for dt in sorted({20,c["minimum_pt"],c["minimum_pt"]+1}):
                    if dt*39>=2**31:
                        continue
                    j=dict(signals=x+[x[-1]]*(40-len(x)),times=[dt*j for j in range(40)],cut=8)
                    for mode,model in (("original",t["model"]),("omit",alt)):
                        yield dict(idx=i,stage=c["stage"],prefix=k,dt=dt,repo=t["repo"],mode=mode,model=model,job=j)


def score(out,rows):
    tests=[]
    for key,v in grouped([t for t in rows if t["mode"]!="hidden"],lambda r:(r["idx"],r["stage"],r["prefix"],r["dt"])).items():
        if len(v)!=2:
            continue
        a,b=v
        k=a["stage"]
        _,log=run(a["model"],a["job"],record=True)
        enabled=any(e[0]==k and e[1] for x in log for e in x["events"])
        shift=10 if len(a["model"]["stages"])>4 else 4
        assert not any(y>>(shift+k)&1 for y in a["python"])
        changed=any(y>>(shift+k)&1 for y in b["python"])
        tests.append(dict(idx=key[0],stage=k,prefix=key[2],dt=key[3],enabled=enabled,restored=changed))
    jsonl(out/"counterfactuals.jsonl",tests)
    jsonl(out/"ineffective.jsonl",(t for t in tests if not t["restored"]))
    return dict(pairs=len(tests),activated=sum(t["enabled"] for t in tests),
                hidden=sum(t["mode"]=="hidden" for t in rows),restored=sum(t["restored"] for t in tests),
                witnessed=len({(t["idx"],t["stage"]) for t in tests if t["restored"] and t["enabled"]}))


def main(base,source):
    if "--plan" in sys.argv:
        sys.argv.remove("--plan")
        command(lambda out:scan(out,source),__doc__)
    else:
        dual.main(base,lambda:grid(base),score)


if __name__=="__main__":
    main(BASE,exp205.BASE)
