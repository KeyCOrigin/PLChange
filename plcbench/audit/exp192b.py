"""Score local models before held-out simulation labels. The known line is regression only."""
import sys
from ..core.data import ROOT,read
from . import exp175,exp186,exp192,exp193
from .common import command,jsonl
from .exp97 import check_native

BASE=ROOT/"evidence/192b-local"


def prepare(out):
    check_native(exp192.BASE/"predictions")
    if exp192.lock()!=read(exp192.BASE/"predictions/lock.json"):
        raise ValueError("stale protocol")
    rows=[]
    for name,panels in (("old",exp186.tasks()),("fresh",exp193.panels())):
        for i,(m,b) in enumerate(panels):
            rows.append(dict(id=f"{name}.{i}",group=name+"."+m["phase"],meta=m,width=4,
                             versions=len(next(iter(b.values()))[1]),allowed=sorted(b),all=b))
    jsonl(out/"banks.jsonl.gz",rows)
    return dict(n=len(rows))


if __name__=="__main__":
    if "--prepare" in sys.argv:
        sys.argv.remove("--prepare")
        command(prepare,__doc__)
    else:
        exp175.main(BASE,None,None)
