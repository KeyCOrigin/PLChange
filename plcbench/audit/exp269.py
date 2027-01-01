"""Post-hoc calibration on other owners only. Check if single-version scores fail merely by offset."""
from ..core.data import ROOT
from ..correction import margin
from ..probes.local import MODELS
from .common import command,jsonl,grouped,read_rows
from .exp97 import check_native
from . import exp242,exp243,exp252

BASE=ROOT/"evidence/269-calibration"


def fit(pairs):
    """Training accuracy, then distance from zero, then conservative threshold. Positive iff >."""
    possible={v for row in pairs for v in row}
    if not possible:
        raise ValueError("empty fold")
    possible.update([0,min(possible)-1])
    def criterion(t):
        correct=sum(int(a>t)+int(b<=t) for a,b in pairs)
        return correct,-abs(t),t
    return max(possible,key=criterion)


def run(out):
    for base in (exp242.BASE,exp243.BASE,exp252.BASE):
        check_native(base/"result")
    raw=read_rows(exp242.BASE/"result/pairs.jsonl")
    previous={r["id"]:r for r in read_rows(exp243.BASE/"result/predictions.jsonl")}
    lengths={r["id"]:r["chars"] for r in read_rows(exp252.BASE/"result/stress.jsonl")}
    keys={k for r in raw for t in r["versions"].values() for k in t["keys"]}
    values={n:exp243.scores(n,keys) for n in MODELS}
    pairs=[]
    for t in raw:
        scores={}
        for name,weights in values.items():
            scores[name]=[margin([weights[k] for k in t["versions"][s]["keys"]]) for s in exp242.VERSIONS]
            assert scores[name]==[v[name] for v in previous[t["id"]]["details"]]
        scores["length"]=[-n for n in lengths[t["id"]]]
        pairs.append(dict(id=t["id"],owner=t["repo"].split("/")[0].lower(),scores=scores,repo=t["repo"],
                          objects=[t[k] for k in exp242.VERSIONS],keys=[k for v in t["versions"].values() for k in v["keys"]]))
    folds=[]
    results=[]
    for owner,test in grouped(pairs,lambda r:r["owner"]).items():
        train=[r for r in pairs if r["owner"]!=owner]
        for k in ("objects","keys"):
            assert not {s for r in train for s in r[k]}&{s for r in test for s in r[k]}
        thresholds={key:fit([r["scores"][key] for r in train]) for key in (*MODELS,"length")}
        held=[dict(id=t["id"],owner=owner,repo=t["repo"],
                   pred={k:[v>thresholds[k] for v in vs] for k,vs in t["scores"].items()}) for t in test]
        folds.append(dict(held=owner,training=len(train),testing=len(held),thresholds=thresholds,
                          scores=exp243.tabulate(held)))
        results.extend(held)
    assert len(results)==len(raw)==len({r["id"] for r in results})
    jsonl(out/"folds.jsonl",folds)
    jsonl(out/"predictions.jsonl",results)
    jsonl(out/"failures.jsonl",[dict(id=t["id"],rule=k,miss=not v[0],false_alarm=v[1]) for t in results
                               for k,v in t["pred"].items() if v!=[True,False]])
    return dict(folds=len(folds),pooled=exp243.tabulate(results),
                macro_accuracy={k:sum(t["scores"][k]["accuracy"] for t in folds)/len(folds)
                                for k in thresholds})


if __name__=="__main__":
    command(run,__doc__)
