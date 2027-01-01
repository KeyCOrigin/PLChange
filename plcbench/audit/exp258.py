"""Measure when the side-channel price overtakes the feedback premium. One historical controller."""
from collections import Counter
from ..core.data import ROOT
from ..verification.portfolio import decide,offers
from .common import command,grouped,jsonl
from . import exp246,exp256,exp257

BASE=ROOT/"evidence/258-frontier"


def thresholds(p):
    now=decide(p,0,quality="unverified")
    known=[v["execution"] for v in offers(p) if v["method"]=="observe"]
    if not known or now["status"]!="planned":
        return dict(advantage=None)
    diff=now["price"]-min(known)
    return dict(advantage=diff,trusted_max=(diff-1 if diff>0 else None),
                one_flip_max=((diff-1)//3 if diff>0 else None))


def run(out):
    rows=[]
    checks=[]
    for hold in (1,3,8):
        for info,b in exp257.banks(hold):
            v=exp246.judge(b)
            proof=v["proof"]
            limits=thresholds(proof)
            fixed=proof["hidden"]["plans"]["fixed"].get("price")
            feedback=v["unverified"].get("price")
            rows.append(dict(info,**limits,fixed=fixed,hidden=feedback,active=bool(fixed and feedback<fixed),
                             **{k:v[k] for k in ("decision","unverified","triple","expensive")}))
            if hold!=3:
                continue
            fees={20,5000}
            for k in ("trusted_max","one_flip_max"):
                if limits.get(k) is not None:
                    fees.update((limits[k],limits[k]+1))
            for c in exp256.compare(b,fees):
                limit=limits.get("one_flip_max" if c["errors"] else "trusted_max")
                if fixed is not None and limits["advantage"] is not None:
                    assert (c["old"]["method"]=="observe")==bool(limit is not None and c["fee"]<=limit)
                checks.append(dict(info,**c))
    jsonl(out/"curves.jsonl",rows)
    jsonl(out/"breakpoints.jsonl.gz",checks)
    jsonl(out/"failed.jsonl",[t for t in rows if t["decision"]["status"]!="planned"])
    return dict(checks=len(checks),hybrid_wins=sum(r["saving"]>0 for r in checks),peak=max(r["saving"] for r in checks),
          grid={str(h):dict(n=len(v),active=sum(r["active"] for r in v),
          tested={k:Counter(r[k].get("method","unresolved") for r in v) for k in ("decision","triple","expensive")})
                for h,v in grouped(rows,lambda r:r["hold"]).items()})


if __name__=="__main__":
    command(run,__doc__)
