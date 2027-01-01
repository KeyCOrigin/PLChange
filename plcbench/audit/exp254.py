"""Retrospective micro-contracts. Compare original local guards against explicit expected behavior."""
from itertools import product
import re
from ..core.data import ROOT
from ..networks.flow import tokens,expression
from ..networks.timeline import OPS
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import exp242,exp243

BASE=ROOT/"evidence/254-contracts"
# Each domain and requirement is hand supplied after review. No autonomous contract discovery.
B=(0,1)
CONTRACTS={
    14:("watchdog only after first connection",r"mqttwatchdog\(in\s*:=\s*(.+?)\);",
        {"fbcomm.bconnected":B,"bmqtteverconnected":B},lambda live,ever:ever and not live),
    32:("normal iff not over limit",r"i_xok\s*:=\s*(.+?),",
        {"boverallowableenergy":B},lambda over:not over),
    46:("internal request with ready reader",r"^if (.+) then$",
        {"bexecute":B,"binnerexec":B,"fbread.bbusy":B,"fbread.berror":B},
        lambda external,internal,busy,error:internal and not busy and not error),
    50:("saturating increment",r"ntripcount\s*:=\s*(.+);",
        {"ntripcount":range(6)},lambda n:n+1 if n<5 else 5),
    52:("mode selected and not homed",r"^if (.+) then$",
        {"stmotionstage.nhomingmode":B,"e_epicshomecmd.none":(0,),"stmotionstage.bhomed":B},
        lambda mode,none,homed:mode!=none and not homed),
    57:("valid state or transition",r"i_xok\s*:=\s*(.+?),",
        {"getstate":(-1,0,1),"bintransition":B},lambda state,transition:state>0 or transition),
    61:("busy during execute",r"^bbusy\s*:=\s*(.+);",{"bexecute":B},lambda execute:execute),
    63:("normal iff not tripped",r"i_xok\s*:=\s*(.+?),",{"btripped":B},lambda trip:not trip),
    72:("non-excluded request is present",r"^if (.+) then$",
        {"nreqid":B,"pmps_gvl.excluded_assertion_id":(0,),"member":B},
        lambda request,excluded,member:request!=excluded and member),
    79:("count only unmasked first channel",r"^rtfault_ig1\(clk\s*:=\s*(.+?)\);",
        {"i_xtriggerig1":B,"xtrigger":B},lambda channel,masked:channel and not masked)
}


def evaluate(ast,env):
    op,*args=ast
    if op=="id":
        return env[args[0]]
    if op=="const":
        return args[0]
    if op=="not":
        return int(not evaluate(args[0],env))
    if op in ("min","max"):
        return (min if op=="min" else max)(evaluate(a,env) for a in args)
    if op not in OPS:
        raise ValueError("unsupported operation")
    return int(OPS[op](*(evaluate(a,env) for a in args)))


def parse(text):
    text=text.replace("checkrequestinpool(nreqid)","member")
    m=re.fullmatch(r"(min|max)\(([^,]+),([^,]+)\)",text)
    if m:
        return [m[1],expression(tokens(m[2])),expression(tokens(m[3]))]
    return expression(tokens(text))


def run(out):
    check_native(exp242.BASE/"result")
    examples=[]
    records=[]
    for t in read_rows(exp242.BASE/"result/pairs.jsonl"):
        i=t["id"]
        if i not in CONTRACTS:
            continue
        title,pattern,domain,expected=CONTRACTS[i]
        expressions=[]
        for rows,lines in exp242.inspect(exp242.pair(t))[1]:
            found,=[m[1] for n,s in rows if n in lines and (m:=re.search(pattern,s))]
            expressions.append(parse(found))
        tests=[]
        for values in product(*domain.values()):
            env=dict(zip(domain,values,strict=True))
            actual=[evaluate(e,env) for e in expressions]
            truth=int(expected(*values))
            tests.append(dict(id=i,env=env,target=truth,actual=actual))
        examples.extend(tests)
        def fail(v):
            return [any(t["target"]!=t["actual"][j] for t in v) for j in range(2)]
        records.append(dict(id=i,requirement=title,n=len(tests),
                            pred=dict(full=fail(tests),first=fail(tests[:1]),last=fail(tests[-1:]),
                                      extremes=fail([tests[0],tests[-1]]))))
    assert {r["id"] for r in records}==CONTRACTS.keys()
    jsonl(out/"checks.jsonl",examples)
    jsonl(out/"counterexamples.jsonl",(t for t in examples if t["actual"]!=[t["target"]]*2))
    jsonl(out/"contracts.jsonl",records)
    return dict(conditions=len(examples),eligible=len(records),**exp243.tabulate(records))


if __name__=="__main__":
    command(run,__doc__)
