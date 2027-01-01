"""Direct timer pin assignments and a conservative detector for duplicated paired PT bindings."""
import re
from .shared import Shared
from .flatten import ref,walk
from .flow import TIMED,Reader,names,const
from .callgraph import VARS,literal
from .catalog import scopes,build,ERRORS


def materialize(p):
    """Persistent input cells, read at invocation time. Only for executions without injected resets."""
    mapping={}
    for q in p["sites"]:
        if p["stages"][q] in TIMED:
            for pin,ty in (("in","bool"),("pt","time")):
                k=q[:-1]+pin
                if any(n[0]=="set" and n[1]==k for n in walk(p["ops"])):
                    mapping[k]="$pin:"+k
                    p["decl"][mapping[k]]=dict(type=ty,scope="pin",input=False,initial=const(0,ty))
    if not mapping:
        return []
    def rename(tree):
        if isinstance(tree,list):
            return [rename(e) for e in tree]
        return mapping.get(tree,tree)
    def patch(seq):
        out=[]
        for n in seq:
            if n[0]=="branch":
                for _,body in n[2]:
                    body[:]=patch(body)
                n[3]=patch(n[3])
            elif n[0]=="call":
                for i,k in enumerate(("in","pt"),2):
                    target=mapping.get(n[1][:-1]+k)
                    if target:
                        if n[i]:
                            if any(x in mapping.values() for x in names(n[i])):
                                raise ValueError("read_during_pin_transfer")
                            out.append(["set",target,n[i],n[-1]])
                        n[i]=ref(target)
            out.append(n)
        return out
    p["dynamic"].update(mapping[k] for k in p["dynamic"]&mapping.keys())
    p["ops"]=patch(rename(p["ops"]))
    return sorted(mapping.values())


def mirror(name):
    for a,b in (("high","low"),("open","close"),("start","stop"),("left","right"),("up","down")):
        for x,y in ((a,b),(b,a)):
            if name.count(x)==1 and y not in name:
                yield x,y,name.replace(x,y)


def assignments(u):
    for n in Reader(u).parse():
        if n.op=="set" and n.key.endswith(".pt"):
            yield n.key[:-3],n.expr,n.line
        if n.op=="call" and "pt" in n.expr:
            yield n.key,n.expr["pt"],n.line


def duplicated(p,u):
    """Require paired instance and parameter names, one unused input, and top-level bindings."""
    timers={k for k,v in u.variables.items() if v["type"] in TIMED}
    fields={k for k,v in u.variables.items() if v["kind"]=="var_input" and v["type"]=="time"}
    if len(timers)<2 or len(fields)<2:
        return
    calls=list(assignments(u))
    body=VARS.sub("",u.src)
    for timer,expr,line in calls:
        if timer not in timers or expr[0]!="id" or expr[1] not in fields:
            continue
        for x,y,twin in mirror(timer):
            if twin not in timers or x not in expr[1] or u.variables[twin]["type"]!=u.variables[timer]["type"]:
                continue
            unused=expr[1].replace(x,y)
            if unused not in fields or re.search(r"\b"+re.escape(unused)+r"\b",body):
                continue
            both=[c for c in calls if c[0] in (timer,twin)]
            if len(both)!=2 or not any(k==twin and v==expr for k,v,_ in both):
                continue
            actual=[]
            for parent,call in p.parents.get(u.name,[]):
                args=call["actual"] or {}
                actual.append(dict(**call["loc"],a=literal(args.get(expr[1])),b=literal(args.get(unused))))
            yield dict(reference=timer,suspect=twin,used=expr[1],unused=unused,
                       lines={k:n for k,_,n in both},calls=actual,kind=u.variables[timer]["type"])


def inspect(fs):
    for path,files,missing in scopes(fs):
        try:
            p,_=build(files)
            link=Shared(p,files)
        except ERRORS:
            yield dict(project=path,status="declarations")
            continue
        for u in p.all():
            if u.kind not in ("program","function_block"):
                continue
            info=dict(project=path,unit=u.name,file=u.file,complete=not missing)
            try:
                for r in duplicated(p,u):
                    yield dict(info,status="paired_pt",**r)
                if not any(k.endswith((".in",".pt")) for k in u.writes):
                    continue
                if len(p.defs[u.name])!=1:
                    raise ValueError("ambiguous_unit")
                raw=link.local(u)
                if materialize(raw):
                    for r in link.candidates(raw):
                        if r["status"]!="eligible" or any(k.startswith("$pin:") for k in r["fields"]):
                            yield dict(info,**r)
            except ERRORS as exc:
                yield dict(info,status=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
