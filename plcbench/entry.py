"""Post-holdout adapters for explicit task roots and one-to-one scalar VAR_IN_OUT aliases."""
from copy import deepcopy
import re
from .networks.catalog import build,scopes,ERRORS,IDENT
from .networks.shared import Shared


def adapt(p,name,*,aliases=True,programs=True):
    """Per-root copy. Never share a transformed callee with a second caller or instance."""
    p=deepcopy(p)
    root,=p.defs[name]
    links={}
    mapped=set()
    used={name}
    for call in root.calls:
        inst,ty=call["instance"],call["type"]
        if programs and not ty and inst not in root.variables and len(p.defs.get(inst,[]))==1:
            target=p.defs[inst][0]
            if target.kind=="program" and target.xml and inst not in used:
                target.kind="function_block"
                root.variables[inst]=dict(type=inst,kind="var",value=None)
                used.add(inst)
                continue
        if not aliases or not ty or len(p.defs.get(ty,[]))!=1:
            continue
        child=p.defs[ty][0]
        fields=[k for k,d in child.variables.items() if d["kind"]=="var_in_out"]
        if not fields:
            continue
        if len(fields)!=1 or len(p.parents[ty])!=1 or child.kind!="function_block" or not call["actual"]:
            raise ValueError("non_unique_alias")
        field,=fields
        d=child.variables[field]
        actual=call["actual"].get(field,"").strip()
        desc=root.variables.get(actual,{})
        if (not re.fullmatch(IDENT,actual) or d["type"] not in ("bool","int") or d.get("value")
                or desc.get("type")!=d["type"] or desc.get("kind")!="var" or desc.get("address")
                or actual in mapped or re.search(r"\b(?:adr|ref|reference|pointer|at)\b",child.src+" "+root.src)
                or re.search(r"\b"+re.escape(inst)+r"\."+re.escape(field)+r"\b",root.src)):
            raise ValueError("unsafe_alias")
        d["kind"]="var_input"
        mapped.add(actual)
        links[inst+"."+field]=actual
    return p,root,links,sorted(used-{name})


def rewrite(raw,links):
    """Lower explicit input transfer to a self-copy, and every child write to its actual storage."""
    def change(tree):
        if isinstance(tree,list):
            return [change(x) for x in tree]
        return links.get(tree,tree)
    if links:
        raw["ops"]=change(raw["ops"])
        raw["dynamic"]={change(x) for x in raw["dynamic"]}
        for k in links:
            raw["decl"].pop(k)
    return raw


def extract(fs,*,aliases=True,programs=True,addresses=True):
    for path,files,missing in scopes(fs):
        info=dict(project=path,complete=not missing)
        try:
            p,meta=build(files)
        except ERRORS:
            yield dict(info,status="bad_catalog")
            continue
        adjusted=set()
        if addresses:
            for u in p.all():
                text=re.sub(r"\bat(?=%[iqm])","at ",u.src)
                if text!=u.src:
                    u.src=text
                    adjusted.add(u.name)
        roots=[name for t in meta["tasks"] for name in t["roots"]]
        for u in p.all():
            if u.name not in adjusted and (u.name not in roots or u.kind!="program"):
                continue
            details=dict(info,file=u.file,unit=u.name,address=u.name in adjusted,
                         scheduled=u.name in roots,task=[t for t in meta["tasks"] if u.name in t["roots"]])
            try:
                if len(p.defs[u.name])!=1:
                    raise ValueError("ambiguous_root")
                if u.kind not in ("program","function_block"):
                    continue
                ctx,root,links,direct=adapt(p,u.name,aliases=aliases,programs=programs)
                details.update(links=links,direct=direct)
                link=Shared(ctx,files)
                raw=rewrite(link.local(root),links)
                for r in link.candidates(raw,allow_environment=True):
                    yield dict(details,**r)
            except ERRORS as exc:
                yield dict(details,status=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
