"""Instance-qualified assignments, control dependencies and ordered calls before slicing."""
from collections import defaultdict

from .flow import Reader,STATES,TIMED,const,declarations,expression,names,tokens

INTEGER={"int","sint","dint","uint","usint","udint"}
LIMIT=1500


def ref(k):
    return ["id",k]


def kind(d):
    t=d.get("type","").split(".")[-1]
    return "int" if t in INTEGER else t


def walk(nodes):
    for node in nodes:
        yield node
        if node[0]=="branch":
            for _,body in node[2]:
                yield from walk(body)
            yield from walk(node[3])


def flatten(project,root):
    """Expand nonrecursive FB calls. Child storage is keyed by instance, not declaration type."""
    decl={}
    stages={}
    locations={}
    sites=defaultdict(list)
    dynamic=set()
    expanded=0

    def emit(u,prefix,parents):
        nonlocal expanded
        if u.name in parents or len(parents)>5 or expanded>=96:
            raise ValueError("inline_limit")
        expanded+=1
        local,enums=declarations(u)
        ops=Reader(u).parse()

        def qualify(e):
            if e[0]=="id":
                k=e[1]
                if k in enums:
                    return const(enums[k])
                if "." in k and k.split(".")[0] not in local:
                    value=project.resolve(u,k)
                    if value["ms"] is not None:
                        return const(value["ms"],"time")
                return ref(prefix+k)
            return [qualify(t) if isinstance(t,list) else t for t in e]

        for k,d in local.items():
            ty=kind(d)
            initial=d.get("value")
            decl[prefix+k]=dict(type=ty,scope=d["kind"],input=not prefix and d["kind"]=="var_input",
                                initial=qualify(expression(tokens(initial))) if initial else None)
            if ty in STATES:
                stages[prefix+k+".q"]=ty
            if d.get("address"):
                decl[prefix+k]["address"]=d["address"]
        if len(decl)>5000:
            raise ValueError("symbol_limit")

        active=prefix+"$active"
        returns=any(t=="return" for t in Reader(u).words)
        if returns:
            decl[active]=dict(type="bool",scope="local",input=False,initial=None)
        serial=0

        def stmt(t):
            nonlocal serial
            serial+=1
            label=prefix+str(serial)
            locations[label]=dict(file=u.file,unit=u.name,line=t.line,instance=prefix.rstrip("."))
            if t.op=="return":
                return [["set",active,const(0,"bool"),label]]
            if t.op=="set":
                return [["set",prefix+t.key,qualify(t.expr),label]]
            if t.op in ("case","if"):
                selector=qualify(t.expr) if t.op=="case" else None
                arms=[]
                for cond,body in t.arms:
                    match=[qualify(x) for x in cond] if selector else qualify(cond)
                    arms.append([match,sequence(body)])
                return [["branch",selector,arms,sequence(t.otherwise),label]]
            inst=prefix+t.key
            ty=kind(local.get(t.key,{}))
            args={k:qualify(v) for k,v in t.expr.items()}
            if ty in STATES:
                name="in" if ty in TIMED else "clk"
                if "" in args and name not in args:
                    args[name]=args.pop("")
                if args.get("en")==const(1,"bool"):
                    args.pop("en")
                q=inst+".q"
                if (set(args)-{name,"pt"} or ty not in TIMED and "pt" in args
                        or set(t.arms)-{"q","et"}):
                    dynamic.add(q)
                sites[q].append(label)
                cmd=[["call",q,args.get(name),args.get("pt"),label]]
                for port,target in t.arms.items():
                    cmd.append(["set",prefix+target,ref(inst+"."+port),label])
                return cmd
            found=project.defs.get(ty,[])
            if not found:
                # Unmodelled FB results must never become fresh, controllable Boolean inputs.
                dynamic.update(prefix+k for k in t.arms.values())
                dynamic.add(inst)
                return []
            if len(found)!=1 or found[0].kind!="function_block":
                raise ValueError("ambiguous_callee")
            child=found[0]
            fields,_=declarations(child)
            if any(d["kind"]=="var_in_out" for d in fields.values()):
                raise ValueError("by_reference")
            if any(fields.get(k,{}).get("kind")!="var_input" for k in args):
                raise ValueError("bad_formal")
            if any(fields.get(k,{}).get("kind")!="var_output" for k in t.arms):
                raise ValueError("bad_output")
            # Evaluate all actuals before writing any input of the invoked instance.
            before=[]
            transfer=[]
            for key,val in args.items():
                temp=inst+"$"+str(serial)+"$"+key
                decl[temp]=dict(type=kind(fields[key]),scope="local",input=False,initial=None)
                before.append(["set",temp,val,label])
                transfer.append(["set",inst+"."+key,ref(temp),label])
            body=emit(child,inst+".",parents+(u.name,))
            after=[["set",prefix+target,ref(inst+"."+k),label] for k,target in t.arms.items()]
            return before+transfer+body+after

        def sequence(nodes):
            result=[]
            for t in nodes:
                block=stmt(t)
                if returns and block:
                    result.append(["branch",None,[[ref(active),block]],[],block[0][-1]])
                else:
                    result.extend(block)
            return result

        code=sequence(ops)
        if returns:
            code.insert(0,["set",active,const(1,"bool"),prefix+"1"])
        for key,d in local.items():
            if d["kind"]=="var_temp":
                if d.get("value"):
                    dynamic.add(prefix+key)
                else:
                    code.insert(0,["set",prefix+key,const(0,kind(d)),prefix+"1"])
        return code

    ops=emit(root,"",())
    if sum(1 for _ in walk(ops))>LIMIT:
        raise ValueError("program_limit")
    return dict(decl=decl,stages=stages,locations=locations,sites=dict(sites),
                dynamic=dynamic,ops=ops)


def dependency(program):
    """May-depend graph, plus variables read before a definite write on at least one path."""
    edges=defaultdict(set)
    carry=set()
    selectors=set()
    writers=set()
    for q in program["sites"]:
        edges[q[:-1]+"et"].add(q)

    def visit(nodes,assigned,guards):
        assigned=assigned.copy()
        for op in nodes:
            if op[0]=="branch":
                control=set(guards)
                if op[1]:
                    selector=set(names(op[1]))
                    selectors.update(selector)
                    carry.update(selector-assigned)
                    control.update(selector)
                leaves=[]
                for expr,body in op[2]:
                    if not op[1]:
                        ids=set(names(expr))
                        carry.update(ids-assigned)
                        control.update(ids)
                    leaves.append(visit(body,assigned,control))
                leaves.append(visit(op[3],assigned,control))
                assigned=set.intersection(*leaves)
            else:
                target=op[1]
                used={k for e in op[2:-1] if e for k in names(e)}
                carry.update(used-assigned)
                edges[target].update(used|guards)
                writers.add(target)
                assigned.add(target)
        return assigned
    visit(program["ops"],set(),set())
    return edges,carry,selectors,writers


def closure(keys,graph):
    reached=set(keys)
    todo=list(reached)
    while todo:
        for name in graph.get(todo.pop(),()):
            if name not in reached:
                todo.append(name)
                reached.add(name)
    return reached
