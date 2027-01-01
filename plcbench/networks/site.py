"""Separate executable local slices, environmental assumptions and single-timer controls."""
from ..core.data import sha
from .catalog import scopes,build,ERRORS
from .shared import Shared
from .flow import STATES


def extract(files,*,records=True,shared=True,timing=True):
    cases=[]
    controls=[]
    conditional=[]
    rejected=[]
    meta=[]
    for path,fs,missing in scopes(files):
        try:
            p,data=build(fs,records=records,timing=timing)
            meta.append(dict(path=path,missing=missing,**data))
            linker=Shared(p,fs,enabled=shared)
        except ERRORS as exc:
            rejected.append(dict(project=path,status="declaration_"+type(exc).__name__))
            continue
        for u in p.all():
            if u.kind not in ("function_block","program") or not any(
                    t["type"] in STATES or t["type"] in p.defs for t in u.calls):
                continue
            roots=[t for t in data["tasks"] if u.name in t["roots"]]
            src=dict(file=u.file,unit=u.name,offset=u.offset,project=path,
                     complete_members=not missing,task_roots=roots)
            try:
                if len(p.defs[u.name])!=1:
                    raise ValueError("ambiguous_unit")
                raw=linker.local(u)
                for row in linker.candidates(raw,allow_environment=True):
                    if row["status"]!="eligible":
                        dest=rejected
                    elif row["environment"]:
                        dest=conditional
                    elif row["cohort"]=="single":
                        dest=controls
                    else:
                        dest=cases
                    dest.append(dict(src,**row))
            except (RecursionError,ValueError) as exc:
                rejected.append(dict(src,status=str(exc) if isinstance(exc,ValueError) else "depth_limit"))
    return dict(cases=cases,conditional=conditional,controls=controls,rejected=rejected,projects=meta,
                sources=[dict(path=k,sha256=sha(v)) for k,v in sorted(files.items())])
