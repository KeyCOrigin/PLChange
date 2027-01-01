"""Counterbalance order, compare to fixed-only and cost refusing a branch when the model flips."""
from ..core.data import ROOT
from ..verification.priced import total
from . import exp186,exp192,exp192b,exp193
from .exp143 import banks
from .common import command,read_rows,jsonl,grouped
from .exp97 import check_native


def audit(out):
    raw=exp192b.BASE
    for path in (raw/"frozen",raw/"result",exp186.BASE/"result",exp192.BASE/"predictions",
                 exp193.BASE/"result",exp193.BASE/"predictions"):
        check_native(path)
    labels=read_rows(exp186.BASE/"result/plans.jsonl.gz")+read_rows(exp193.BASE/"result/proofs.jsonl.gz")
    graphs=read_rows(exp192.BASE/"predictions/predictions.jsonl.gz")+read_rows(exp193.BASE/"predictions/predictions.jsonl.gz")
    preds=read_rows(raw/"result/predictions.jsonl.gz")
    trials=[]
    for row,ref,g,p in zip(banks(raw/"bank"),labels,graphs,preds,strict=True):
        meta=row["meta"]
        if row["id"]!=p["id"] or meta!=g["meta"] or any(ref[k]!=v for k,v in meta.items()):
            raise ValueError("wrong trial")
        f,a=ref["plans"]["fixed"],ref["plans"]["feedback"]
        c=p["compact"]
        d=g["decisions"]["main"]["plan"]
        t=dict(id=row["id"],family=row["group"].split(".")[0],**meta,status=f["status"])
        if f["status"]=="planned":
            if c["price"]!=f["price"]:
                raise ValueError("incompatible baselines")
            t.update(label=int(total(a)<total(f)),net_label=int(total(a)<total(c)),benefit=total(c)-total(a),
                     vs_compact=total(c)-total(d),vs_precheck=total(p["plan"])-total(d),
                     fixed=total(f),feedback=total(a),compact=total(c),bound=total(d))
        trials.append(t)
    table={r["id"]:r for r in trials}
    scores=[]
    for r in read_rows(raw/"frozen/decisions.jsonl.gz"):
        t=table[r["id"]]
        if "label" not in t:
            continue
        y=t["label"]
        a,b=r["predictions"]
        scores.append(dict(id=r["id"],method=r["model"]+"."+r["mode"],family=t["family"],target=y,
                           stable=a==b,both=a==b==y,first=a==y,second=b==y,call=a==b==1,
                           benefit=t["benefit"] if a==b==1 else 0))
    jsonl(out/"decisions.jsonl",scores)
    jsonl(out/"failures.jsonl",(s for s in scores if not s["both"]))
    jsonl(out/"trials.jsonl",trials)
    def metrics(v):
        return dict(n=len(v),positive=sum(t["target"] for t in v),both=sum(t["both"] for t in v),
                    stable=sum(t["stable"] for t in v),first=sum(t["first"] for t in v),
                    second=sum(t["second"] for t in v),calls=sum(t["call"] for t in v),
                    benefit=sum(t["benefit"] for t in v))
    return dict(models={k:metrics(v) for k,v in grouped(scores,lambda t:t["family"]+"."+t["method"]).items()},
                graphs={k:dict(planned=len(v),fixed_correct=sum(not t["label"] for t in v),
                               vs_compact=sum(t["vs_compact"] for t in v),
                               vs_precheck=sum(t["vs_precheck"] for t in v),
                               worse=sum(t["vs_compact"]<0 for t in v),
                               label_flips=sum(t["label"]!=t["net_label"] for t in v))
                        for k,v in grouped([t for t in trials if "label" in t],lambda t:t["family"]).items()})


if __name__=="__main__":
    command(audit,__doc__)
