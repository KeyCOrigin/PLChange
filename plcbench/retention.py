"""Closed timing cones. Independent timers are auxiliary co-located controls, never a dependency."""
from collections import Counter
from itertools import combinations
import re
from .entry import adapt,rewrite
from .networks.catalog import scopes,build,ERRORS
from .networks.flow import TIMED,STATES
from .networks.flatten import closure,dependency
from .networks.shared import Shared
from .networks.projection import project_cone
from .networks.pins import materialize
from .networks.chains import signature


def normalize(u):
    """Lower only a declared timer's two simple positional arguments, preserving line numbers."""
    timers={k for k,v in u.variables.items() if v["type"] in TIMED}
    def replace(m):
        if m[1] not in timers:
            return m[0]
        return m[1]+"(in:="+m[2]+",pt:="+m[3]+");"
    u.src=re.sub(r"\bat(?=%[iqm])","at ",u.src)
    u.src=re.sub(r"(?<![\w.])(\w+)[ \t]*\(([ \t]*(?:not[ \t]+)?[a-z_][\w.]*[ \t]*),"
                 r"([ \t]*(?:[a-z_][\w.]*|(?:time|t)#\w+)[ \t]*)\)[ \t]*;",replace,u.src)


def combine(raw,singles):
    g,carry,selectors,writers=dependency(raw)
    for i,(a,b) in enumerate(combinations(singles,2)):
        if i>=32:
            yield dict(status="parallel_cap")
            break
        cone=closure([a,b],g)
        try:
            data=project_cone(raw,cone,carry,selectors,writers,None,10)
            assert set(data["targets"])=={a,b}
            yield dict(data,cohort="parallel",status="eligible",environment=[],sink=[a,b])
        except ValueError as exc:
            yield dict(status=str(exc),sink=[a,b])


def extract(fs,*,syntax=True,shadows=True,aliases=True,parallel=True):
    for project,files,missing in scopes(fs):
        base=dict(project=project,complete=not missing)
        try:
            p,meta=build(files)
            if syntax:
                for u in p.all():
                    normalize(u)
            shared=Shared(p,files)
        except ERRORS as exc:
            yield dict(base,status="declaration_"+type(exc).__name__)
            continue
        for u in p.all():
            if u.kind not in ("program","function_block"):
                continue
            tasks=[t for t in meta["tasks"] if u.name in t["roots"]]
            if not tasks and not any(c["type"] in STATES or c["type"] in p.defs for c in u.calls):
                continue
            src=dict(base,file=u.file,unit=u.name,task=tasks,offset=u.offset)
            try:
                if len(p.defs[u.name])!=1:
                    raise ValueError("ambiguous_unit")
                link,root,links,direct=shared,u,{},[]
                if aliases and u.calls and (tasks or any(c["type"] in p.defs for c in u.calls)):
                    ctx,root,links,direct=adapt(p,u.name,programs=bool(tasks))
                    if links or direct:
                        link=Shared(ctx,files)
                raw=rewrite(link.local(root),links)
                pins=materialize(raw) if shadows else []
                singles=[]
                for r in link.candidates(raw,allow_environment=True):
                    if r["status"]=="eligible" and not r["environment"] and r["cohort"]=="single":
                        singles.append(r["sink"])
                    yield dict(src,**r,pins=sorted(set(pins)&set(r.get("fields",[]))),links=links,direct=direct)
                if parallel and len(singles)>1:
                    for r in combine(raw,singles):
                        yield dict(src,**r,pins=sorted(set(pins)&set(r.get("fields",[]))),links=links,direct=direct)
            except ERRORS as exc:
                yield dict(src,status=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)


def select(records,excluded=()):
    seen=set(excluded)
    counts=Counter()
    for r in sorted(records,key=lambda r:(r["cohort"]=="parallel",not r["complete"],not r["cross_file"],
                                       not r["case"],not r["repeated"],r["repo"],r["file"],r["unit"],r["key"])):
        if r["key"]!=signature(r["model"]):
            raise ValueError("wrong model")
        k=r["repo"],r["cohort"]
        why=("environment" if r["environment"] else "single" if r["cohort"]=="single" else
             "prior" if r["key"] in excluded else "duplicate" if r["key"] in seen else
             "cap" if counts[k]>=4 else "selected")
        if why=="selected":
            counts[k]+=1
            seen.add(r["key"])
        yield dict(r,selection=why,id=signature([r["repo"],r["key"]]))
