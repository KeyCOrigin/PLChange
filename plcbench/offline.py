"""Read-only offline project screening or verified diagnosis on bounded scan banks."""
import argparse
import json
from pathlib import Path

from .chooser import choose
from .verification.routing import verify
from .verification.portfolio import split
from .networks.catalog import ERRORS
from .networks.dispatch import projects
from .networks.site import extract
from .networks.pins import inspect as inspect_pins
from .networks.scanproof import clears
from .method_scan import inspect as inspect_methods
from .external import Controls,methods


def screen(files):
    data=extract(files)
    signals=[]
    errors=[]
    for path,raw in files.items():
        try:
            if path.lower().endswith(".tcpou"):
                signals.extend(dict(file=path,**r) for r in inspect_methods(raw) if r["status"]=="stack_timeout")
            if path.lower().endswith((".view",".content")):
                p=Controls()
                p.feed(raw.decode("utf-8-sig"))
                p.close()
                if p.errors:
                    errors.append(dict(file=path,errors=p.errors))
                signals.extend(dict(file=path,status="external_event",**a) for a in p.actions)
        except ERRORS as exc:
            errors.append(dict(file=path,error=type(exc).__name__))
    signals.extend(r for r in inspect_pins(files) if r["status"]=="paired_pt")
    cases=[]
    for category in ("cases","controls","conditional"):
        for t in data[category]:
            external=[]
            if t["file"].lower().endswith(".tcpou"):
                try:
                    external=list(methods(files[t["file"]],t["fields"]))
                except ERRORS as exc:
                    errors.append(dict(file=t["file"],error=type(exc).__name__))
            candidates=[s for s in clears(t["model"]) if s["calls"]>1]
            signals.extend(dict(status="clear_before_enable",file=t["file"],unit=t["unit"],
                                target=t["targets"][s["stage"]],**s) for s in candidates)
            cases.append(dict(key=t["key"],unit=t["unit"],file=t["file"],kind=category,cohort=t["cohort"],
                              missing_events=t["environment"],shared=t["shared"],methods=external,
                              inputs=t["inputs"],targets=t["targets"],member_complete=t["complete_members"]))
    calendars=[{k:v for k,v in r.items() if k in ("project","status","tasks","gates","base_ms","sink")}
               for r in projects(files)]
    return dict(scope="local projections and review candidates only",signals=signals,errors=errors,
                projects=data["projects"],sources=data["sources"],rejections=data["rejected"],
                tasks=calendars,cases=cases)


def folder(root):
    if not root.is_dir():
        raise ValueError("expected project directory")
    files={}
    skipped=[]
    for p in sorted(root.rglob("*")):
        if not p.name.lower().endswith((".st",".iecst",".tcpou",".tcgvl",".gvl",".plcproj",
                                        ".tctto",".tcdut",".content",".view","globalvars")):
            continue
        k=p.relative_to(root).as_posix()
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()) or p.stat().st_size>512000:
            skipped.append(k)
            continue
        files[k]=p.read_bytes()
    return dict(screen(files),skipped=skipped)


def diagnose(b,w,fee,quality,detail=False):
    if type(w)!=int or w not in (2,3,4) or type(fee)!=int or fee<0 or not b:
        raise ValueError("diagnostic settings")
    for tag,(job,groups) in b.items():
        clock=job["times"]
        if (":" in tag or len(clock)!=16 or any(type(x)!=int or x<0 for x in clock)
                or any(a>=c for a,c in zip(clock,clock[1:])) or any(not g for g in groups)):
            raise ValueError("bad test")
        for group in groups:
            for r in group:
                if len(r)!=w+1 or not all(isinstance(p,str) and len(p)==16 and
                       all(c in "0123456789abcdef"[:1<<w] for c in p) for p in r):
                    raise ValueError("bad response")
    t,p=choose(b,w,fee=fee,quality=quality)
    verify(b,w,p["hidden"]["plans"])
    if "seen" in p:
        for bank,s in zip(split(b),p["seen"],strict=True):
            verify(bank,w,s["plans"])
    branches=[]
    if t["status"]=="planned":
        observed=t["method"]=="observe"
        for i,k in enumerate(t["branches"]):
            plan=(p["seen"][i] if observed else p["hidden"])["plans"][k]
            first=plan["fixed"][0] if k=="fixed" else plan["tree"]["test"]
            branches.append(dict(phase=i if observed else None,method=k,first=first,
                                 worst_path=plan["path"],reports_checked=plan["checked"]))
    return dict(decision=t,start=branches,proof=p if detail else None)


def demo(mode,delay,hold,fee,quality,detail=False,dropout=False):
    from .audit import exp236
    from .audit.common import read_rows
    from .audit.exp97 import check_native
    cases=("manual",) if mode=="manual" else ("before","after")
    matches=[(m,b) for m,b,_ in exp236.banks() if m["modes"]==cases and m["delay"]==delay and m["hold"]==hold]
    (m,b),=matches
    if dropout:
        check_native(exp236.BASE/"result")
        w=next(r for r in read_rows(exp236.BASE/"result/dropout.jsonl.gz") if
               tuple(r["meta"]["modes"])==cases and r["meta"]["delay"]==delay and r["meta"]["hold"]==hold)
        return dict(settings=m,decision=dict(status="unresolved",reason="pre_latch_erasure",
                    phase=w["phase"],pair=w["pair"]),proof=w if detail else None)
    return dict(settings=m,**diagnose(b,3,fee,quality,detail))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group()
    modes.add_argument("--project",type=Path)
    modes.add_argument("--bank",type=Path)
    modes.add_argument("--mode",choices=("manual","command"),default="manual")
    ap.add_argument("--delay",type=int,choices=(6,8),default=6)
    ap.add_argument("--hold",type=int,choices=(1,2,3,4,8),default=3)
    ap.add_argument("--fee",type=int,default=20)
    ap.add_argument("--quality",choices=("trusted","unverified","one_flip"),default="trusted")
    ap.add_argument("--dropout",action="store_true")
    ap.add_argument("--detail",action="store_true")
    args=ap.parse_args()
    if args.dropout and (args.project or args.bank):
        ap.error("dropout has certificates only in the built-in demo")
    if args.project:
        result=folder(args.project)
    elif args.bank:
        src=json.loads(args.bank.read_text(encoding="utf-8"))
        result=diagnose(src["bank"],src["width"],args.fee,args.quality,args.detail)
    else:
        result=demo(args.mode,args.delay,args.hold,args.fee,args.quality,args.detail,args.dropout)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
