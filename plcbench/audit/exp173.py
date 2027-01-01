"""Seal parser and runtime hashes after independent labelled same-scan and cross-file controls."""
from itertools import product
from random import Random
from ..core.data import ROOT,sha,write,read
from ..networks.callgraph import Project
from ..networks.projection import extract
from ..networks.timeline import run,channel
from .common import command,jsonl

BASE=ROOT/"evidence/173-freeze"


def lock():
    paths=["plcbench/networks/"+n+".py" for n in
           ("callgraph","chains","extract","flow","flatten","projection","timeline","flow_native","native")]
    paths+=["plcbench/audit/exp169.py","scripts/index_177.py","docs/exp173-freeze.md"]
    return {s:sha((ROOT/s).read_bytes()) for s in paths}


def verify():
    if lock()!=read(BASE/"result/lock.json"):
        raise ValueError("Parser changed after the split")


def example(direct,symbolic,repeat):
    src="""FUNCTION_BLOCK box
VAR_INPUT x:BOOL; END_VAR VAR_OUTPUT y:BOOL; END_VAR VAR t:TON; END_VAR
t(IN:=x,PT:=T#2ms); y:=t.Q; END_FUNCTION_BLOCK"""
    state,off,on=("phase:(idle,live,spare)","idle","live") if symbolic else ("phase:INT","0","1")
    other="spare" if symbolic else "2"
    call,key=("a(x:=enable);","a.y") if direct else ("a(x:=enable,y=>flag);","flag")
    reset="e(CLK:=FALSE);" if repeat else ""
    code=f"""PROGRAM root
VAR a:box; flag:BOOL; {state}; e:R_TRIG; END_VAR VAR_INPUT enable:BOOL; END_VAR
{call}
CASE phase OF
{off},{other}: IF {key} THEN phase:={on}; END_IF;
{on}: e(CLK:={key}); {reset} IF NOT {key} THEN phase:={off}; END_IF;
ELSE phase:={off}; END_CASE;
END_PROGRAM"""
    r=extract(Project({"block.st":src.encode(),"main.st":code.encode()}),extended=True)
    t,=r["cases"]
    assert t["case"] and t["cross_file"] and t["repeated"]==repeat
    return t["model"]


def expected(bits,repeat):
    count=0
    phase=old=pulse=False
    end=event=""
    for bit in bits:
        count=count+1 if bit else 0
        done=count>=3
        fired=False
        if phase:
            fired=done and not old
            pulse=fired and not repeat
            old=done and not repeat
        phase=done
        end+=str(done+2*pulse)
        event+=str(done+2*fired)
    return end,event


def audit(out):
    rng=Random(173)
    rows=[]
    for a,b,c in product((False,True),repeat=3):
        m=example(a,b,c)
        for i in range(64):
            bits=[rng.choice((0,1,1)) for _ in range(32)]
            path=run(m,dict(signals=bits,times=list(range(32)),cut=8))
            end,event=expected(bits,c)
            rows.append(dict(direct=a,symbolic=b,repeat=c,signals=bits,expected=[end,event],
                             observed=[channel(path),channel(path,4)]))
    bad=[r for r in rows if r["expected"]!=r["observed"]]
    jsonl(out/"controls.jsonl.gz",rows)
    jsonl(out/"failures.jsonl",bad)
    write(out/"lock.json",lock())
    return dict(synthetic=len(rows),mismatches=len(bad))


if __name__=="__main__":
    command(audit,__doc__)
