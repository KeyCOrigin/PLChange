"""Project a closed local cone of ordered ST onto anonymous, bounded typed operations."""
from .chains import signature
from .flatten import closure,dependency,flatten,walk
from .flow import STATES,TIMED

TYPES={"bool","int","time"}


def project_cone(p,cone,carry,selectors,writers,register,limit=4):
    stages=[k for k in p["sites"] if k in cone]
    reg=[register] if register else []
    if len(stages)+len(reg)>limit:
        raise ValueError("too_many_stages")
    if p["dynamic"]&cone:
        raise ValueError("unknown_writer")
    if any(k in writers for q in stages for k in (q[:-1]+"in",q[:-1]+"clk",q[:-1]+"pt",q[:-1]+"et")):
        raise ValueError("direct_pin_write")
    symbols={k:i for i,k in enumerate(stages)}
    times={q[:-1]+"et":i for i,q in enumerate(stages) if p["stages"][q] in TIMED}
    fields=sorted(cone-set(stages)-set(times))
    if len(fields)>96:
        raise ValueError("register_limit")
    types=[]
    first=[]
    ports=[]
    initial=[]
    constants=set()
    for k in fields:
        d=p["decl"].get(k)
        if not d or d["type"] not in TYPES or d["scope"] in ("var_external","var_in_out"):
            raise ValueError("unresolved_operand")
        if d["scope"]=="constant":
            constants.add(k)
            if k in writers:
                raise ValueError("constant_write")
        ty=d["type"]
        value=d["initial"]
        if value is None:
            if ty=="time" and k not in writers or d["input"] and ty!="bool":
                raise ValueError("unbound_parameter")
            value=["const",0,ty]
        if value[0]!="const" or value[2]!=ty:
            raise ValueError("initializer")
        if abs(value[1])>86400000:
            raise ValueError("initial_range")
        if d["input"] and ty=="bool":
            if k in writers:
                raise ValueError("input_write")
            ports.append(len(types))
        elif d["initial"] and d["scope"]!="constant":
            initial.append(k)
        types.append(ty)
        first.append(value[1])
    if len(ports)>10:
        raise ValueError("wide_inputs")
    ids={k:i for i,k in enumerate(fields)}

    def map_expr(e):
        op=e[0]
        if op=="id":
            key=e[1]
            if key in symbols:
                return ["q",symbols[key]],"bool"
            if key in times:
                return ["et",times[key]],"time"
            if key not in ids:
                raise ValueError("missing_dependency")
            return ["v",ids[key]],types[ids[key]]
        if op=="const":
            if abs(e[1])>86400000:
                raise ValueError("constant_range")
            return e,e[2]
        if op=="unsupported":
            raise ValueError("unsupported_expression")
        a,ta=map_expr(e[1])
        if op=="not" and ta=="bool":
            return [op,a],"bool"
        if len(e)!=3:
            raise ValueError("operand_type")
        b,tb=map_expr(e[2])
        if ta==tb:
            if op in ("=","<>","<",">","<=",">="):
                return [op,a,b],"bool"
            if op in ("and","&","or","xor") and ta=="bool":
                return [op,a,b],"bool"
            if op in ("/","mod") and ta=="int" and b[0]=="const" and b[1]>0:
                return [op,a,b],"int"
            if op in ("+","-") and ta=="int":
                return [op,a,b],"int"
        raise ValueError("operand_type")

    def checked(e,ty):
        x,t=map_expr(e)
        if t!=ty:
            raise ValueError("type_mismatch")
        return x

    case_regs=set()
    sites=[]
    def lower(ops):
        result=[]
        for node in ops:
            op,k=node[:2]
            if op=="branch":
                arms=[lower(body) for _,body in node[2]]
                default=lower(node[3])
                count=len(arms)
                if not default:
                    while count and not arms[count-1]:
                        count-=1
                if not count and not default:
                    continue
                if k is None:
                    branches=[[checked(node[2][i][0],"bool"),arms[i]] for i in range(count)]
                    result.append(["if",branches,default])
                else:
                    values=set()
                    expr=checked(k,"int")
                    if expr[0]=="v":
                        case_regs.add(expr[1])
                    branches=[]
                    for i in range(count):
                        labels=[]
                        for raw in node[2][i][0]:
                            val=checked(raw,"int")
                            if val[0]!="const" or val[1] in values or not 0<=val[1]<=32767:
                                raise ValueError("case_label")
                            labels.append(val[1])
                            values.add(val[1])
                        branches.append([labels,arms[i]])
                    result.append(["case",expr,branches,default])
            elif k in cone:
                loc=p["locations"][node[-1]]
                sites.append(dict(op=op,target=k,**loc))
                if op=="set":
                    if k not in ids:
                        raise ValueError("pin_assignment")
                    result.append(["set",ids[k],checked(node[2],types[ids[k]])])
                else:
                    result.append(["call",symbols[k],checked(node[2],"bool") if node[2] else None,
                                   checked(node[3],"time") if node[3] else None])
        return result

    ops=lower(p["ops"])
    for q in stages:
        calls=[n for n in walk(p["ops"]) if n[0]=="call" and n[1]==q]
        if not any(x[2] for x in calls):
            raise ValueError("no_enable")
        if p["stages"][q] in TIMED and not any(x[3] for x in calls):
            raise ValueError("no_preset")
    if len(sites)>256:
        raise ValueError("statement_limit")
    model=dict(ops=ops,types=types,first=first,ports=ports,stages=[p["stages"][q] for q in stages],
               register=ids[register] if register else None)
    return dict(model=model,key=signature(model),targets=stages+reg,fields=fields,sites=sites,
                case=bool(case_regs),inputs=[fields[i] for i in ports],initial=initial,
                carried=sorted(set(fields)&carry&writers),repeated=any(len(p["sites"][q])>1 for q in stages),
                cross_file=len({t["file"] for t in sites})>1)


def candidates(project,u,limit=4):
    p=flatten(project,u)
    g,carry,selectors,writers=dependency(p)
    seen=set()
    for sink in p["sites"]:
        cone=closure([sink],g)
        stages=cone&set(p["sites"])
        if not any(p["stages"][k] in TIMED for k in stages):
            continue
        # Reserve a second diagnostic target only for a real feedback register.
        # A shared raw input or a write followed by a same-scan read is insufficient.
        register=None
        if len(stages)==1:
            possible=sorted((carry&writers&cone)-stages,key=lambda v:(v not in selectors,v))
            register=next((v for v in possible if sink in closure([v],g) and
                           p["decl"].get(v,{}).get("type") in ("bool","int") and
                           p["decl"][v]["scope"] not in ("local","var_temp")),None)
            if not register:
                yield dict(status="no_link",sink=sink)
                continue
        key=tuple(sorted(cone))
        if key in seen:
            continue
        seen.add(key)
        try:
            r=project_cone(p,cone,carry,selectors,writers,register,limit)
            family="wide" if len(stages)>4 else ("register" if register else "blocks")
            if limit>4:
                r["outputs"]=sorted(k for k in cone if p["decl"].get(k,{}).get("scope")=="var_output")
                r["arcs"]={k:sorted(g[k]) for k in sorted(cone) if k in g}
            yield dict(r,status="eligible",cohort=family,sink=sink)
        except ValueError as e:
            yield dict(status=str(e),sink=sink)




def extract(project,*,extended=False):
    rows=[]
    rejected=[]
    for u in project.all():
        if u.kind not in ("program","function_block"):
            continue
        if not any(t["type"] in STATES or t["type"] in project.defs for t in u.calls):
            continue
        src=dict(file=u.file,unit=u.name)
        try:
            if not extended and len(project.defs[u.name])!=1:
                raise ValueError("ambiguous_unit")
            if extended:
                src.update(offset=u.offset,alternate_roots=len(project.defs[u.name]))
            for row in candidates(project,u,10 if extended else 4):
                (rows if row["status"]=="eligible" else rejected).append(dict(src,**row))
        except (RecursionError,ValueError) as e:
            rejected.append(dict(src,status=str(e) if isinstance(e,ValueError) else "depth_limit"))
    return dict(cases=rows,rejected=rejected,sources=project.sources)
