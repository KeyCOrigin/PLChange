"""Held-out simulation settings on the same line. No new repository claim."""
from itertools import product
import sys
from ..core.data import ROOT,read
from ..verification.routing import solve
from ..verification.compact import fixed
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp185,exp186,exp192

BASE=ROOT/"evidence/193-settings"


def panels():
    raw=exp186.data()
    for dt,hold,delta,kind in product(exp185.PERIODS,(1,3,5),(3,5,6,7),("stable","vary")):
        # No tuning on these offsets. Half of the requested reset times are unavailable.
        cuts=range(8,61,2)
        meta=dict(dt=dt,hold=hold,delta=delta,phase=kind)
        yield meta,exp186.menu(raw,dt,hold,delta,kind,cuts=cuts)


def forecast(out):
    check_native(exp192.BASE/"predictions")
    if exp192.lock()!=read(exp192.BASE/"predictions/lock.json"):
        raise ValueError("changed graph model")
    return exp192.forecasts(out,panels(),{k:exp192.OPTIONS[k] for k in ("main","collapse","cap64")})


def audit(out):
    check_native(BASE/"predictions")
    preds=read_rows(BASE/"predictions/predictions.jsonl.gz")
    rows=[]
    proofs=[]
    for (meta,b),r in zip(panels(),preds,strict=True):
        if r["meta"]!=meta:
            raise ValueError("new input")
        refs=solve(b,4,["fixed","feedback"])
        refs["compact"]=fixed(b,4)
        if refs["fixed"].get("price")!=refs["compact"].get("price"):
            raise ValueError("compact disagreement")
        for row in exp192.evaluate(r,b,refs):
            row.update(compact_work=refs["compact"]["work"])
            rows.append(row)
        proofs.append(dict(meta,plans=refs))
    jsonl(out/"proofs.jsonl.gz",proofs)
    return exp192.report(out,rows)


if __name__=="__main__":
    pred="--predict" in sys.argv
    if pred:
        sys.argv.remove("--predict")
    command(forecast if pred else audit,__doc__)
