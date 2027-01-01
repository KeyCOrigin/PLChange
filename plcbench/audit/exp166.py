"""Offline entry point from raw typed files or checked trajectory banks. Final accounting."""
from tempfile import TemporaryDirectory
from pathlib import Path
from ..verification.preflight import local,live_bank,plan,example
from ..core.data import ROOT
from .common import command,jsonl,read_rows,grouped
from .exp97 import check_native
from .exp158 import BASE as FIXED
from .exp164 import BASE as RESULT

BASE=ROOT/"evidence/166-preflight"
FIXTURE={
    "cell.st":"""FUNCTION_BLOCK cell
VAR_INPUT request : BOOL; delay : TIME; END_VAR
VAR first : TON; last : TOF; END_VAR
first(IN:=request, PT:=delay);
last(IN:=first.Q, PT:=T#20ms);
END_FUNCTION_BLOCK""",
    "main.st":"""PROGRAM launcher
VAR left,right: cell; END_VAR
left(delay:=timing.fast, request:=x);
right(delay:=timing.slow, request:=y);
END_PROGRAM""",
    "timing.gvl":"""VAR_GLOBAL CONSTANT
fast: TIME:=T#21ms;
slow: TIME:=T#60ms;
END_VAR"""}


def paired():
    with TemporaryDirectory() as d:
        for name,text in FIXTURE.items():
            (Path(d)/name).write_text(text)
        return local(Path(d))


def ledger(items):
    gain=sum(t["gain"] for t in items)
    work=sum(t["extra"] for t in items)
    return dict(planned=len(items),activated=sum(t["choice"]=="feedback" for t in items),
                trials_saved=sum(t["saved"][0] for t in items),bits_saved=sum(t["saved"][1] for t in items),
                ms_saved=sum(t["saved"][2] for t in items),execution_points_saved=gain,
                extra_work=work,net_millipoints_saved=gain*1000-work,
                breakeven_fee=round(1000*gain/work,4) if work>0 and gain else None)


def run(out):
    check_native(FIXED/"result")
    check_native(RESULT/"result")
    data=paired()
    if len(data["slices"])!=2:
        raise ValueError("Lost individual calls")
    examples=[]
    for s in data["slices"]:
        bank,logs=live_bank(s)
        examples.append(dict(slice=s,blocked=logs,result=plan(bank,2,audit=True)))
    if [r["slice"]["net"]["blocks"][0][1] for r in examples]!=[21,60]:
        raise ValueError("Instance collision")
    jsonl(out/"typed.jsonl.gz",examples)
    probes=[]
    for key in ("gated.ready","gated.all","gated.invalid","953e876d6524442658ae"):
        bank,w=example(key)
        probes.append(dict(key=key,result=plan(bank,w,audit=True)))
    jsonl(out/"examples.jsonl.gz",probes)
    rows=[r for r in read_rows(RESULT/"result/scores.jsonl.gz") if r["group"]=="regression"]
    compact=read_rows(FIXED/"result/proofs.jsonl.gz")
    identities={r["id"]:r["group"] for r in read_rows(FIXED/"result/bills.jsonl")}
    chosen={r["id"]:r["decision"]["plan"] for r in read_rows(RESULT/"result/evidence.jsonl.gz")
            if r["group"]=="regression"}
    paid=[]
    for t,proof in zip(rows,compact,strict=True):
        if t["id"]!=proof["id"]:
            raise ValueError("Unmatched row")
        if t["status"]!="planned":
            continue
        a=proof["compact"]
        b=chosen.get(t["id"],a)
        saved=[x-y for x,y in zip(a["path"],b["path"],strict=True)]
        if saved[0]*1000+saved[1]*20+saved[2]!=t["gain"]:
            raise ValueError("Wrong charge")
        paid.append(dict(t,group=identities[t["id"]],saved=saved))
    groups=grouped(paid,lambda t:t["group"])
    jsonl(out/"bills.jsonl",paid)
    jsonl(out/"frozen_choice_sensitivity.jsonl",[dict(group=g,uses=n,fee=fee,
          saving=sum(n*1000*t["gain"]-fee*t["extra"] for t in v))
          for g,v in groups.items() for n in (1,2,5,10,100) for fee in (0,1,10,100,1000)])
    jsonl(out/"groups.jsonl",[dict(group=g,**ledger(v)) for g,v in groups.items()])
    return dict(examples=len(examples)+len(probes),cases=len(rows),excluded=len(rows)-len(paid),**ledger(paid))


if __name__=="__main__":
    command(run,__doc__)
