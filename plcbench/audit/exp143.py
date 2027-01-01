"""Historical, native-checked banks. Emit only pre-planning evidence and proposed routes."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..verification.screen import inspect,route
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp125 import library,prepare
from .exp135 import data,sectors,feed

BASE=ROOT/"evidence/143-screen"


def old():
    for batch in (False,True,"fourth"):
        cases,nets,menus,raw=library(batch)
        for k,c in sorted(cases.items()):
            if c["kind"]!="source":
                continue
            bank,log=prepare(c,menus,raw)
            free={t:(menus[c["versions"][0]][t],[raw[v,t] for v in c["versions"]]) for t in c["actions"]}
            yield dict(id=k,group="historical",width=c["width"],topology=c["topology"],
                       versions=len(c["versions"]),allowed=sorted(bank),all=free,
                       blocked={t:v for t,v in log.items() if not v["ok"]})
    nets,menus,raw=data()
    for test in sectors():
        modes,keep=feed(test)
        bank={tag:(job,[raw[v,tag] for v in modes]) for tag,job in menus[modes[0]].items()}
        yield dict(id=".".join(test),group="permission",width=4,topology="cap",
                   versions=len(modes),allowed=sorted(t for t in bank if keep(t)),all=bank)


def build(out):
    rows=list(old())
    jsonl(out/"banks.jsonl.gz",rows)
    return dict(banks=len(rows),actions=sum(len(r["allowed"]) for r in rows))


def banks(folder=BASE/"bank"):
    check_native(folder)
    return read_rows(folder/"banks.jsonl.gz")


def allowed(row):
    return {k:row["all"][k] for k in row["allowed"]}


def decide(r):
    bank=allowed(r)
    w=r["width"]
    features=inspect(bank,w)
    alternatives={"nominal":inspect(bank,w,nominal=True),"sink":inspect(bank,w,sink=True),
                  "free":inspect(r["all"],w) if len(bank)!=len(r["all"]) else features}
    return dict(id=r["id"],group=r["group"],width=w,versions=r["versions"],features=features,
                choice=route(features),controls=alternatives)


def predict(out,folder):
    rows=[decide(r) for r in banks(folder)]
    jsonl(out/"predictions.jsonl.gz",rows)
    return {g:dict(n=len(rs),calls=sum(r["choice"]=="feedback" for r in rs),
                   reasons=dict(Counter(r["features"]["reason"] for r in rs)))
            for g,rs in grouped(rows,lambda r:r["group"]).items()}


if __name__=="__main__":
    flag="--prepare" in sys.argv
    if flag:
        sys.argv.remove("--prepare")
    command(build if flag else lambda out:predict(out,BASE/"bank"),__doc__)
