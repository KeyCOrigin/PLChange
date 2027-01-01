"""Lock two single-version classifiers, context selection, threshold and controls before review."""
from ..core.data import ROOT,write,sha,read
from ..correction import screen,margin
from .common import command,jsonl

BASE=ROOT/"evidence/241-rules"


def lock():
    return {p:sha((ROOT/p).read_bytes()) for p in (
        "plcbench/correction.py","plcbench/networks/callgraph.py","plcbench/probes/propose_local.py",
        "plcbench/probes/local.py","plcbench/probes/hypotheses.py","plcbench/audit/exp241.py",
        "docs/exp239-protocol.md","evidence/240-history/result/candidates.jsonl")}


def verify():
    if lock()!=read(BASE/"result/lock.json"):
        raise ValueError("screen drift")


def run(out):
    write(out/"lock.json",lock())
    results=[]
    for clause,want in (("x := x;",True),("a := not a;",False),("z := x or x;",True),
                        ("a := x;\na := a + 1;",False),("a := x;\na := 1;",True),
                        ("if a = ab then",False),("if a = a then",True),("if true then",True),
                        ("bopen := bclose;",True),("f();\nf();",True),("if not a then",False)):
        alerts=list(screen(enumerate(clause.splitlines(),1)))
        assert bool(alerts)==want
        results.append(dict(test=clause,expected=want,alerts=alerts))
    assert margin([[1,4],[1,4]])==0 and margin([[1,4],[4,1]])>0
    jsonl(out/"controls.jsonl",results)
    return dict(controls=len(results),static="any alert",local="mean oriented logit > 0",neutral="negative")


if __name__=="__main__":
    command(run,__doc__)
