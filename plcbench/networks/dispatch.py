"""Compile one non-preemptive release calendar into a single ordered storage model."""
from math import gcd
from .shared import Shared
from .catalog import build,scopes,ERRORS
from .flatten import ref


def compose(p,files,tasks,*,reverse=False):
    if not tasks or any(not t["us"] or t["us"]%1000 for t in tasks):
        raise ValueError("unsupported_clock")
    if len({t["priority"] for t in tasks})!=len(tasks):
        raise ValueError("tied_priority")
    order=sorted(tasks,key=lambda t:t["priority"],reverse=reverse)
    link=Shared(p,files)
    combined=dict(ops=[],decl={},sites={},locations={},dynamic=set(),stages={})
    used=set()
    gates={}
    for t in order:
        gate="@release"+str(t["priority"])
        gates[gate]=t["us"]//1000
        combined["decl"][gate]=dict(type="bool",scope="clock",input=True,initial=None)
        body=[]
        for name in t["roots"]:
            if name in used or len(p.defs.get(name,()))!=1 or p.defs[name][0].kind!="program":
                raise ValueError("unresolved_or_reentered_root")
            used.add(name)
            part=link.local(p.defs[name][0],name+".")
            body.extend(part.pop("ops"))
            for k,d in part.items():
                combined[k].update(d)
        combined["ops"].append(["branch",None,[[ref(gate),body]],[],gate])
    for row in link.candidates(combined):
        if row["status"]=="eligible":
            row["gates"]={k:gates[k] for k in row["inputs"] if k in gates}
            row["roots"]=[k for t in order for k in t["roots"]]
            row["base_ms"]=gcd(*gates.values())
        yield row


def job(t,n=32,*,word=0,offsets=None,all_due=False):
    """Generate release bits from time only. External signals cannot override the calendar."""
    samples=[]
    times=[i*t["base_ms"] for i in range(n)]
    for tm in times:
        value=pos=0
        for j,k in enumerate(t["inputs"]):
            if k in t["gates"]:
                period=t["gates"][k]
                phase=(offsets or {}).get(k,0)
                if not 0<=phase<period or phase%t["base_ms"]:
                    raise ValueError("off_grid")
                bit=all_due or tm%period==phase
            else:
                bit=(word>>pos)&1
                pos+=1
            value|=int(bit)<<j
        samples.append(value)
    return dict(times=times,signals=samples,cut=n//2)


def projects(fs):
    for path,files,missing in scopes(fs):
        if not any(k.lower().endswith(".tctto") for k in files):
            continue
        info=dict(project=path,missing=missing)
        try:
            p,data=build(files)
            info.update(tasks=data["tasks"])
            if any(r.get("file","").lower().endswith(".tctto") for r in data["issues"]):
                raise ValueError("partial_calendar")
            found=list(compose(p,files,data["tasks"]))
            for r in found or [dict(status="no_timed_cone")]:
                yield dict(info,**r)
        except ERRORS as exc:
            yield dict(info,status=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
