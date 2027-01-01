"""Pre-price control for two known misses plus new, paired synthetic cost and visibility sweeps."""
from collections import Counter
from random import Random
import sys
from ..core.data import ROOT
from ..verification.compact import fixed
from ..verification.third import fallback
from ..verification.routing import verify,solve
from ..verification.priced import total
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp162 import latent

BASE=ROOT/"evidence/176c-bound"


def samples():
    for key,b in latent():
        yield "old",key,b
    rng=Random(176003)
    for k in range(200):
        masks=rng.sample(range(1,32),3+k%6)
        delays=rng.choices([2,5,8,40,80,150,300],k=len(masks))
        for versions in (1,2):
            for skew in (False,True):
                bank={}
                for j,m in enumerate(masks):
                    dt=delays[j] if skew else 10
                    groups=[]
                    for v in range(versions):
                        paths=["0"*16]+["0"*8+("4" if m>>(p+v*3)&1 else "0")*8 for p in range(3)]
                        groups.append([paths])
                    bank[str(j)]=(dict(cut=8,times=[dt*i for i in range(16)]),groups)
                yield f"synthetic.{versions}."+("skew" if skew else "flat"),str(k),bank


def predict(out):
    rows=[]
    for g,k,b in samples():
        rows.append(dict(group=g,id=k,bank=b,before=fallback(b,3),tight=fallback(b,3,tight=True)))
    jsonl(out/"decisions.jsonl.gz",rows)
    return dict(cases=dict(Counter(r["group"] for r in rows)))


def score(out):
    check_native(BASE/"predictions")
    rows=[]
    proofs=[]
    for item in read_rows(BASE/"predictions/decisions.jsonl.gz"):
        b=item["bank"]
        a=item["before"]["plan"]
        d=item["tight"]["plan"]
        f=item["tight"]["features"]
        plans=solve(b,3,["fixed","feedback"])
        old,tree=plans.values()
        c=fixed(b,3)
        verify(b,3,dict(**plans,before=a,tight=d,compact=c))
        if len({v["status"] for v in (a,d,tree,old,c)})!=1:
            raise ValueError("feasibility")
        r=dict(group=item["group"],id=item["id"],status=d["status"],choice=item["tight"]["choice"],
               work=d["work"],extra=d["work"]-c["work"],increment=d["work"]-a["work"])
        if r["status"]=="planned":
            if c["price"]!=old["price"] or c["price"]<f.get("fixed_floor",0) or tree["price"]>d["price"]:
                raise ValueError("bound")
            r.update(before=a["price"]-tree["price"],regret=d["price"]-tree["price"],
                     saving=c["price"]-d["price"],gain=c["price"]-tree["price"],
                     depth=tree["rounds"],net=total(c)-total(d))
            if r["before"] or r["regret"] or r["gain"]:
                proofs.append(dict(r,plans=plans))
        rows.append(r)
    jsonl(out/"comparisons.jsonl.gz",rows)
    jsonl(out/"witnesses.jsonl.gz",proofs)
    jsonl(out/"failures.jsonl.gz",(r for r in rows if r.get("regret") or r["status"]!="planned"))
    groups=grouped(rows,lambda r:r["group"])
    jsonl(out/"cost.jsonl",(dict(group=k,fee=fee,uses=u,
               net_milli=sum(1000*r.get("saving",0)*u-r["extra"]*fee for r in v))
               for k,v in groups.items() for u in (1,5,50) for fee in (1,10,100,1000,10000)))
    return {k:dict(n=len(v),solved=sum("gain" in r for r in v),positive=sum(bool(r.get("gain")) for r in v),
                   before=sum(bool(r.get("before")) for r in v),after=sum(bool(r.get("regret")) for r in v),
                   work_added=sum(r["increment"] for r in v),net=sum(r.get("net",-r["extra"]) for r in v))
            for k,v in groups.items()}


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else score,__doc__)
