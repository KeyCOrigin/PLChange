"""Connect scoped arguments to bounded Boolean slices and necessary port conditions."""
from collections import Counter
from itertools import combinations

from .callgraph import CALL,FB,WRITE,literal
from .chains import parse_args,project,signature,shape
from .extract import JUMP,boolean
from .reachable import admit,binding,resolve


def implications(u,ports,start,end):
    """Backward through unique straight-line writes. Never infer conjuncts across OR."""
    assigned={}
    for m in WRITE.finditer(u.src,0,start):
        if len(u.writes.get(m[1],()))!=1 or u.writes[m[1]][0][0]!=m[2].strip():
            continue
        if start-m.start()<=4096 and not JUMP.search(u.src[m.end():end]):
            assigned[m[1]]=m
    edges=[]
    for port,key in enumerate(ports):
        def walk(name,value,pos,path):
            if name in ports and name!=key:
                if name not in u.writes or name in assigned and assigned[name].end()<=pos:
                    edges.append(dict(condition=[port,trigger],requires=[ports.index(name),value],via=path))
                return
            if name not in assigned or len(path)>=8:
                return
            m=assigned[name]
            if m.end()>pos:
                return
            symbols={}
            try:
                node=boolean(m[2],{},symbols)
            except ValueError:
                return
            keys=list(symbols)

            def need(expr,v):
                op=expr[0]
                if op=="not":
                    need(expr[1],1-v)
                elif (op=="and" and v) or (op=="or" and not v):
                    for arg in expr[1:]:
                        need(arg,v)
                elif op=="port":
                    walk(keys[expr[1]],v,m.start(),path+[u.loc(m.start())["line"]])
            need(node,value)
        for trigger in (0,1):
            walk(key,trigger,start,[])
    return edges


def restrictions(ctx,job,groups):
    for edge in ctx["requires"]:
        i,x=edge["condition"]
        j,y=edge["requires"]
        for scan,w in enumerate(job["signals"]):
            if ((w>>i)&1)==x and ((w>>j)&1)!=y:
                return False,dict(reason="implication",scan=scan,edge=edge)
    # Previous-Q constraints use hexadecimal traces when width is four.
    rules=[]
    for i,r in enumerate(ctx["ports"]):
        if r["kind"]=="previous":
            target=[(w>>i)&1 for w in job["signals"]]
            for a,paths in enumerate(groups):
                for b,line in enumerate(paths):
                    for c,s in enumerate(line):
                        actual=[0]+[(int(ch,16)>>r["stage"])&1 for ch in s[:-1]]
                        if actual!=target:
                            return False,dict(reason="previous",port=i,version=a,clock=b,world=c,
                                              scan=next(j for j,t in enumerate(actual) if t!=target[j]))
            r=dict(kind="checked")
        rules.append(r)
    return admit(dict(ports=rules),job,groups)


def runs(u,log):
    typed={c["pos"]:c["type"] for c in u.calls if c["type"] in FB}
    if len(typed)<2 or len(typed)>256:
        log["unit_size"]+=1
        return
    recent=[]
    for m in CALL.finditer(u.src):
        if m.start() not in typed:
            continue
        try:
            r=parse_args(m[2],typed[m.start()])
            if isinstance(r["pt"],int) and r["kind"] in ("ton","tof"):
                raw=next(c["actual"] for c in u.calls if c["pos"]==m.start())
                if literal((raw or {}).get("pt"))!=r["pt"]:
                    raise ValueError("invalid_literal")
        except ValueError as exc:
            log[str(exc)]+=1
            continue
        recent=[(a,b) for a,b in recent[-8:] if m.start()-a.end()<=4096
                and not JUMP.search(u.src[a.end():m.start()])]
        for size in (3,2,1):
            for group in combinations(recent,size):
                calls=[*group,(m,r)]
                meta={}
                try:
                    net,_=project(calls,u.src,bindings=meta)
                except ValueError as exc:
                    log[str(exc)]+=1
                    continue
                yield calls,net,meta
        recent.append((m,r))


def slices(p,log=None):
    log=Counter() if log is None else log
    for u in p.all():
        for calls,net,meta in runs(u,log):
            src=u.src
            a,z=calls[0][0].start(),calls[-1][0].end()
            context=binding(src,calls,meta)
            context["requires"]=implications(u,meta["ports"],a,z)
            for path,error in p.contexts(u):
                if error:
                    log[error]+=1
                    continue
                info={name:p.resolve(u,term,path) for term,name in meta["timers"].items()}
                times={name:r["ms"] for name,r in info.items() if r["ms"] is not None}
                ctx=dict(context,times=times)
                concrete=resolve(net,ctx)
                statuses=[r["status"] for r in info.values()]
                status="known"
                if len(times)!=len(info):
                    status="unresolved"
                elif any(x in ("initial","db_initial") for x in statuses):
                    status="initial"
                yield dict(**u.loc(a),lines=[u.loc(m.start())["line"] for m,_ in calls],
                           route=[dict(instance=t["instance"],**t["loc"]) for _,t in path],
                           names=meta["ports"],resolution=info,status=status,context=ctx,
                           net=concrete,width=len(calls),key=signature([concrete,ctx]),shape=shape(net))


def scan(p):
    log=Counter()
    rows=list(slices(p,log))
    return dict(sources=p.sources,timers=list(p.timers()),slices=rows,exclusions=dict(log))
