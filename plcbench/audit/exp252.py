"""Historical sensitivity to label order, repeated paths, owner dominance and excerpt size."""
from collections import Counter
from math import comb
from ..core.data import ROOT
from ..probes.local import MODELS
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native
from . import exp242,exp243

BASE=ROOT/"evidence/252-bias"


def sign(x):
    return (x>0)-(x<0)


def summarize(v):
    c=Counter(v)
    n=c[1]+c[-1]
    return dict(better=c[1],worse=c[-1],tied=c[0],half_credit=(c[1]+c[0]/2)/len(v),
                sign_test=min(1.,2*sum(comb(n,i) for i in range(1+min(c[1],c[-1])))/2**n))


def partitions(pairs):
    owners=grouped(pairs,lambda r:r["repo"].split("/")[0])
    biggest=max(owners,key=lambda k:len(owners[k]))
    yield "all",pairs
    yield "other_owners",[r for k,v in owners.items() if k!=biggest for r in v]
    yield "one_per_file",[v[0] for v in grouped(pairs,lambda r:(r["repo"],r["path"])).values()]
    for k,v in owners.items():
        yield "owner."+k,v


def run(out):
    for base in (exp242.BASE,exp243.BASE):
        check_native(base/"result")
    pairs=read_rows(exp242.BASE/"result/pairs.jsonl")
    records=read_rows(exp243.BASE/"result/predictions.jsonl")
    by_id={r["id"]:r for r in records}
    rows=[]
    for t in pairs:
        s=by_id[t["id"]]
        direct=s["pred"]
        order={n:sum(a!=b for a,b in zip(direct[n+"_direct"],direct[n+"_reverse"],strict=True)) for n in MODELS}
        views=exp242.inspect(exp242.pair(t))[1]
        sizes=[sum(len(z) for _,z in v) for v,_ in views]
        ranks={n:sign(s["details"][0][n]-s["details"][1][n]) for n in MODELS}
        ranks["shorter"]=sign(sizes[1]-sizes[0])
        rows.append(dict(id=t["id"],flipped=order,rank=ranks,chars=sizes))
    lookup={r["id"]:r for r in rows}
    result={}
    for k,v in partitions(pairs):
        items=[lookup[t["id"]] for t in v]
        result[k]=dict(pairs=len(v),flipped={n:sum(t["flipped"][n] for t in items) for n in MODELS},
                       ranking={n:summarize([t["rank"][n] for t in items]) for n in (*MODELS,"shorter")},
                       screens=exp243.tabulate([by_id[t["id"]] for t in v]))
    jsonl(out/"stress.jsonl",rows)
    jsonl(out/"subsets.jsonl",[dict(group=k,**v) for k,v in result.items()])
    jsonl(out/"inversions.jsonl",[t for t in rows if any(v<0 for v in t["rank"].values())])
    return {k:{f:v[f] for f in ("pairs","flipped","ranking")} for k,v in result.items() if not k.startswith("owner.")}


if __name__=="__main__":
    command(run,__doc__)
