"""Run a bounded extra check on the first observation. Historical ablation only."""
import sys
from ..core.data import ROOT
from ..verification.preview import preview
from ..verification.screen import route
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp143 import banks,allowed
from .exp144 import BASE as OLD,metrics,bill

BASE=ROOT/"evidence/145-preview"


def predict(out):
    rows=[]
    for r in banks():
        bank=allowed(r)
        f=preview(bank,r["width"])
        raw=preview(bank,r["width"],compress=False)
        if any(f[k]!=raw[k] for k in f if k!="work"):
            raise ValueError("Compression changed choice")
        rows.append(dict(id=r["id"],features=f,choice=route(f),raw_work=raw["work"],
                         first=preview(bank,r["width"],limit=1)))
    jsonl(out/"predictions.jsonl.gz",rows)
    return dict(banks=len(rows),calls=sum(r["choice"]=="feedback" for r in rows))


def run(out):
    check_native(OLD/"result")
    check_native(BASE/"prediction")
    old=read_rows(OLD/"result/policies.jsonl.gz")
    predictions=read_rows(BASE/"prediction/predictions.jsonl.gz")
    rows=[]
    for r,p in zip(old,predictions,strict=True):
        f=p["features"]
        if p["id"]!=r["id"] or r["direct"]!=(f["reason"]=="single"):
            raise ValueError("Changed input")
        if r["status"]=="planned" and f["reason"]=="branch":
            if f["upper"]-f["gap"]<r["plans"]["feedback"]["price"]:
                raise ValueError("Infeasible preview")
        controls=dict(**r["controls"],optimism=r["features"],one=p["first"],
                      dense=dict(f,work=p["raw_work"]))
        rows.append(dict(r,features=f,choice=p["choice"],controls=controls))
    summary={}
    for g,items in grouped(rows,lambda r:r["group"]).items():
        stats=metrics(items)
        summary[g]=dict(c=stats["confusion"],delta=stats["vs_fixed"])
    jsonl(out/"bills.jsonl.gz",[bill(r) for r in rows if r["status"]=="planned"])
    jsonl(out/"misses.jsonl.gz",[r for r in rows if r["status"]=="planned" and bill(r)["gold"]!=r["choice"]])
    jsonl(out/"grid.jsonl.gz",[dict(group=g,uses=n,fee=fee,**metrics(group,n,fee))
          for g,group in grouped(rows,lambda r:r["group"]).items()
          for n in (1,10,100) for fee in (0,1,10,100,1000)])
    return summary


if __name__=="__main__":
    flag="--predict" in sys.argv
    if flag:
        sys.argv.remove("--predict")
    command(predict if flag else run,__doc__)
