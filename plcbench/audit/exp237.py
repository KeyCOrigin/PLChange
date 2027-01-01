"""Exercise offline CLI decisions, break-even prices and fault support against the captured oracle."""
from collections import Counter
from ..core.data import ROOT
from ..offline import diagnose
from ..verification.portfolio import decide
from . import exp236
from .common import command,jsonl,read_rows
from .exp97 import check_native

BASE=ROOT/"evidence/237-tool"


def run(out):
    check_native(exp236.BASE/"result")
    refs=read_rows(exp236.BASE/"result/verified.jsonl.gz")
    rows=[]
    for (meta,b,_),r in zip(exp236.banks(),refs,strict=True):
        assert meta["hold"]==r["hold"] and meta["delay"]==r["delay"] and list(meta["modes"])==r["modes"]
        offers=r["proof"]
        hidden=decide(offers,quality="unverified").get("price")
        observed=decide(offers,0).get("price")
        mark=hidden-observed if hidden is not None else 0
        for fee in sorted({20,5000,mark,max(0,mark-1),mark+1}):
            for quality in ("trusted","one_flip","unverified"):
                plan=diagnose(b,3,fee,quality)
                cost=decide(offers,fee,quality=quality)
                assert all(cost.get(k)==plan["decision"].get(k) for k in ("method","status","price"))
                if hidden is not None:
                    expected=min(hidden,observed+fee*(3 if quality=="one_flip" else 1)) if quality!="unverified" else hidden
                    assert plan["decision"]["price"]==expected
                    assert (plan["decision"]["method"]=="observe")==(expected<hidden)
                rows.append(dict(meta=meta,fee=fee,quality=quality,break_even=mark,**plan))
    jsonl(out/"sweep.jsonl.gz",rows)
    jsonl(out/"abstentions.jsonl",(t for t in rows if t["decision"]["status"]!="planned"))
    return dict(n=len(rows),routes=Counter(r["decision"].get("method","unresolved") for r in rows))


if __name__=="__main__":
    command(run,__doc__)
