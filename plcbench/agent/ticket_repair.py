"""Construct local ST repairs and query one disagreement without reading the target."""
from collections import Counter
from functools import lru_cache
from itertools import combinations

from .issue_st import interpret,parse,signature,same
from .ticket_agent import words,changes


def emit(tree):
    op,*kids=tree
    if op=="var":
        return kids[0]
    if op=="const":
        return str(kids[0]).upper()
    vals=list(map(emit,kids))
    if op in ("min","max","limit"):
        return op.upper()+"("+", ".join(vals)+")"
    if op[0]=="u":
        return op[1:].upper()+" ("+vals[0]+")"
    return "("+(" "+op.upper()+" ").join(vals)+")"


def operations(node,fresh,known):
    op,*args=node
    if op=="var":
        kind=known[args[0]]
        for name in fresh:
            if type(fresh[name]) is bool and kind=="bool":
                yield 5,("var",name)
                for connector in ("and","or"):
                    yield 3,(connector,node,("var",name))
        return
    if op=="const":
        return
    if op in ("and","or"):
        yield 4,args[0]
        yield 4,args[1]
    for i,child in enumerate(args):
        for weight,other in operations(child,fresh,known):
            yield weight,(op,*args[:i],other,*args[i+1:])


@lru_cache(maxsize=20000)
def meta(expr):
    variables={}
    ast=parse(expr)
    kind=signature(ast,variables,set())
    return ast,variables,kind


def proposals(site,text,x,expected):
    ast,known,kind=meta(site.text)
    fresh={n:v for n,v in x.items() if n not in known}
    if expected is not None and ast[0]=="const" and not x:
        if "#" in site.text:
            yield 20,"T#"+str(expected)+"ms"
        else:
            yield 20,str(expected).upper()
    for weight,candidate in operations(ast,fresh,known):
        yield weight,emit(candidate)
    if kind=="bool":
        extras=[n for n,v in fresh.items() if type(v) is not bool]
        guards=[]
        for a,b in combinations(extras,2):
            for op in ("=","<>",">","<"):
                guards.append((4,f"({a} {op} {b})"))
        for n in extras:
            for op in ("<>","=",">"):
                guards.append((3 if op=="<>" else 2,f"({n} {op} 0)"))
        for name,value in fresh.items():
            if type(value) is bool:
                guards.extend([(1,name),(1,"NOT "+name)])
        for score,guard in guards:
            for op in ("AND","OR"):
                yield score,f"({site.text}) {op} {guard}"
    for weight,candidate in changes(site,text):
        yield (min(1,weight) if x else weight),candidate


def locate(project,text,x,observed):
    request=words(text)
    rank=project.rank(text,[])
    candidates=[]
    for file_rank,ix in enumerate(rank):
        for site in project.sites[ix]:
            try:
                ast,known,kind=meta(site.text)
            except ValueError:
                continue
            common=known.keys()&x.keys()
            absent=known.keys()-x.keys()
            if (x or observed is not None) and absent:
                continue
            if observed is not None and not same(interpret(ast,x),observed):
                continue
            match=sum(min(request[w],3) for w in words(site.code))
            score=40*len(common)+8/(file_rank+1)+min(20,match)
            if x and not common:
                score-=50
            candidates.append((score,ix,site))
    return sorted(candidates,key=lambda item:-item[0])


def suggest(project,text,obs,used=()):
    """Inputs are observations of the ORIGINAL code. No file labels or target line."""
    first=obs[0]
    x=first.get("inputs",{})
    expected=first.get("expected")
    locations=locate(project,text,x,first.get("observed"))
    options={}
    for base,ix,s in locations[:65]:
        kind=meta(s.text)[2]
        for bonus,value in proposals(s,text,x,expected):
            if value==s.text or (ix,s.line,value) in used:
                continue
            try:
                ast,names,out=meta(value)
                if out!=kind:
                    continue
                if any("expected" in q and not same(interpret(ast,q["inputs"]),q["expected"]) for q in obs):
                    continue
            except (ValueError,KeyError,TypeError):
                continue
            includes=len(names.keys()&x.keys())
            missing=len(x.keys()-names.keys())
            # Prefer smaller local changes; observed names give support, not an exact target set.
            score=base+bonus+2*includes-0.5*missing-0.001*len(value)
            key=(ix,s.line,value)
            options[key]=max(score,options.get(key,-1e9))
    return [dict(file=ix,line=n,value=v) for ix,n,v in sorted(options,key=lambda k:-options[k])]


def distinguish(options,point):
    """Find a one-coordinate perturbation that disagrees among plausible proposals."""
    if not options or not point:
        return None
    focus=options[0]
    by_expr={o["value"] for o in options if (o["file"],o["line"])==(focus["file"],focus["line"])}
    if len(by_expr)<2:
        return None
    best=None
    for name,x in sorted(point.items()):
        levels=[not x] if type(x) is bool else [0,1,-1,2]
        for v in levels:
            if v==x or (name.startswith("len(") and v<0):
                continue
            inputs=dict(point)
            inputs[name]=v
            hist=Counter(interpret(parse(expr),inputs) for expr in by_expr)
            rank=len(by_expr)-max(hist.values())
            if rank and (best is None or rank>best[0]):
                best=rank,inputs
    return best[1] if best else None
