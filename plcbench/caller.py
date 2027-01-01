"""Trace direct task invocations and conservatively recover fixed and TON-toggle actuals."""
from copy import deepcopy
import re
from .networks.flow import Reader


def walk(seq):
    for n in seq:
        yield n
        if n.op in ("if","case"):
            for _,body in n.arms:
                yield from walk(body)
            yield from walk(n.otherwise)


def direct(p,meta,t):
    choices=[]
    for task in meta["tasks"]:
        for name in task["roots"]:
            for root in p.defs.get(name,[]):
                for call in root.calls:
                    if call["type"]==t["unit"]:
                        choices.append((task,root,call["instance"]))
    if len(choices)!=1:
        raise ValueError("multiple_callers" if choices else "no_task_edge")
    task,root,instance=choices[0]
    if (root.kind!="program" or len(p.defs[root.name])!=1 or not task["us"]
            or task["us"]%1000 or not 1000<=task["us"]<=1000000):
        raise ValueError("ambiguous_schedule")
    seq=Reader(root).parse()
    calls=[n for n in walk(seq) if n.op=="call" and n.key==instance]
    if len(calls)!=1 or calls[0] not in seq or any(n.op=="return" for n in walk(seq)):
        raise ValueError("conditional_or_multiple")
    return root,seq,calls[0],task


def drives(p,root,seq,call,inputs):
    """No external writes assumed. Refuse pointer escapes, addresses and nonlocal storage."""
    if not inputs:
        raise ValueError("no_ports")
    nodes=list(walk(seq))
    def check(k,ty):
        d=root.variables.get(k,{})
        if d.get("type")!=ty or d.get("kind")!="var" or d.get("address"):
            raise ValueError("nonlocal")
        if (re.search(r"\b(?:adr\s*\(|ref=)\s*"+re.escape(k)+r"\b",root.src)
                or any(x==root.name+"."+k for u in p.all() for x in u.writes)
                or any(n.op=="call" and k in n.arms.values() for n in nodes)):
            raise ValueError("external")
        if ty=="bool" and d["value"] not in (None,"true","false"):
            raise ValueError("unknown_initial")
        return int(d.get("value")=="true")
    result=[]
    for port in inputs:
        arg=call.expr.get(port,[])
        if arg in (["const",1,"bool"],["const",0,"bool"]):
            result.append(dict(kind="fixed",initial=arg[1],port=port))
            continue
        if not arg or arg[0]!="id":
            raise ValueError("non_scalar_actual")
        k=arg[1]
        initial=check(k,"bool")
        setters=[n for n in nodes if n.op=="set" and n.key==k]
        if not setters:
            result.append(dict(kind="fixed",initial=initial,port=port,actual=k))
            continue
        if len(setters)!=1 or setters[0].expr!=["not",["id",k]]:
            raise ValueError("unsupported_writer")
        guards=[n for n in seq if n.op=="if" and len(n.arms)==1 and n.arms[0][1]==setters and not n.otherwise]
        if len(guards)!=1:
            raise ValueError("unsupported_guard")
        g=guards[0]
        cond=g.arms[0][0]
        if cond[0]!="id" or not cond[1].endswith(".q"):
            raise ValueError("guard_not_timer")
        timer=cond[1][:-2]
        check(timer,"ton")
        timers=[n for n in nodes if n.op=="call" and n.key==timer]
        if (len(timers)!=1 or timers[0] not in seq or not seq.index(timers[0])<seq.index(g)<seq.index(call)
                or any(n.op=="set" and n.key.startswith(timer+".") for n in nodes)):
            raise ValueError("timer_order")
        preset=timers[0].expr.get("pt",[])
        gate=timers[0].expr.get("in",[])
        if (len(preset)!=3 or preset[0]!="const" or preset[2]!="time" or preset[1]<=0
                or not gate or gate[0]!="and" or gate[1]!=["not",cond] or gate[2][0]!="id"
                or set(timers[0].expr)!={"in","pt"}):
            raise ValueError("unexpected_timer")
        flag=gate[2][1]
        if not check(flag,"bool") or any(n.op=="set" and n.key==flag for n in nodes):
            raise ValueError("dynamic_enable")
        result.append(dict(kind="toggle",initial=initial,port=port,actual=k,timer=timer,
                           preset=preset[1],enabled=flag,lines=[timers[0].line,g.line,setters[0].line]))
    if len({r["actual"] for r in result if "actual" in r})!=sum("actual" in r for r in result):
        raise ValueError("aliased_actuals")
    return result


def closed(model,bindings,relax=()):
    """Append independent caller timers after child stages, but run them before child operations."""
    m=deepcopy(model)
    if len(bindings)!=len(m["ports"]) or m["register"] is not None:
        raise ValueError("unsupported composition")
    kept=[]
    before=[]
    for field,r in zip(m["ports"],bindings,strict=True):
        if r["kind"] in relax:
            kept.append(field)
            continue
        m["first"][field]=r["initial"]
        if r["kind"]=="toggle":
            stage=len(m["stages"])
            m["stages"].append("ton")
            before.append(["call",stage,["not",["q",stage]],["const",r["preset"],"time"]])
            before.append(["if",[[["q",stage],[["set",field,["not",["v",field]]]]]],[]])
        elif r["kind"]!="fixed":
            raise ValueError("unknown drive")
    m["ports"]=kept
    m["ops"]=before+m["ops"]
    return m
