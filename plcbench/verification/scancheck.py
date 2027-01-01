"""Plan and replay offline interventions on typed ST projections. Never execute project sources."""
import argparse
from collections import Counter
from pathlib import Path

from ..core.data import dump
from ..networks.linked import resolve
from ..networks.scanproof import clears
from ..networks.trials import actions
from ..networks.timeline import run,channel
from .ambiguity import propose
from .joint import joint
from .retest import clocks
from .routing import solve,verify


def load(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Pass a local project directory")
    files={}
    sidecars={}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        ext=path.suffix.lower()
        extra=ext in (".tcdut",".plcproj") or path.name.lower()=="globalvars"
        if not extra and ext not in (".st",".scl",".tcpou",".tcgvl",".gvl",".db",".exp",".iecst"):
            continue
        if len(files)+len(sidecars)>=120 or path.stat().st_size>512000:
            raise ValueError("Select a subproject of <=120 files, <=512000 bytes per file")
        (sidecars if extra else files)[path.relative_to(folder).as_posix()]=path.read_bytes()
    if not files:
        raise ValueError("No ST or supported TwinCAT files")
    return resolve(files,sidecars)


def summary(project):
    entries=[]
    for i,t in enumerate(project["cases"]):
        info={k:t[k] for k in ("file","unit","cohort","targets","key","inputs","outputs","carried",
                                 "initial","cross_file","case","repeated")}
        entries.append(dict(info,index=i,first_clears=clears(t["model"])))
    errors=[r["path"] for r in project["sources"] if "error" in r]
    return dict(files=len(project["sources"]),failed_files=errors,available=entries,
                exclusions=Counter(t["status"] for t in project["rejected"]),
                bindings=project["bindings"],missing=project["missing_members"])


def trial(t,view):
    if t["cohort"]=="wide":
        raise ValueError("More than four sites. Inventory only")
    m=t["model"]
    bank={}
    for j in actions(m):
        rows=[]
        for ts in clocks(j["times"]):
            paths=[run(m,dict(j,times=ts),site) for site in [None,*range(len(t["targets"]))]]
            rows.append([channel(p,4 if view=="event" else 0) for p in paths])
        bank[j["probe"]]=[j,[rows]]
    return bank


def decision(b,w,method,audit=False,details=False):
    result=joint(b,w) if method=="joint" else propose(b,w,limit=256)
    p=result["plan"]
    report=dict(status=p["status"],route=result["mode"],method=method,
                work=p["work"],tests=len(b),width=w,checked=False)
    if p["status"]=="planned":
        report.update(price=p["price"],rounds=p["rounds"],worst_path=p["path"])
        key=p["fixed"][0] if "fixed" in p else p["tree"]["test"]
        name,mask=key.rsplit(":",1)
        report.update(first_test=b[name][0],first_mask=int(mask))
    else:
        report.update(indistinguishable=p["pair"])
    if audit:
        refs=solve(b,w,["fixed","feedback"])
        verify(b,w,dict(**refs,selected=p))
        if any(v["status"]!=p["status"] for v in refs.values()):
            raise ValueError("inconsistent diagnosis")
        report.update(checked=True,prices={k:v.get("price") for k,v in refs.items()})
        if "price" in p:
            report["regret"]=p["price"]-refs["feedback"]["price"]
    if details:
        report.update(plan=p,actions={k:j for k,(j,_) in b.items()})
    return report


def demo(phase,audit=False,details=False):
    from ..audit.exp186 import data,menu
    delay=0 if phase=="known" else 4
    b=menu(data(),1000,2,delay,phase)
    return dict(scope="simulated phase stress on one historical projection",phase=phase,
                late_scans=delay,period_ms=1000,hold=2,
                decision=decision(b,4,"joint" if phase=="vary" else "graph",audit,details))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    target=parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--project",type=Path)
    target.add_argument("--demo",choices=("known","stable","vary"))
    parser.add_argument("--index",type=int,help="Zero-based case from the project inventory")
    parser.add_argument("--view",choices=("end","event"),default="end")
    parser.add_argument("--audit",action="store_true",help="Compare full policies and replay noisy reports")
    parser.add_argument("--details",action="store_true",help="Include branches and action definitions")
    args=parser.parse_args()
    if args.demo:
        if args.index is not None:
            parser.error("--index requires --project")
        out=demo(args.demo,args.audit,args.details)
    else:
        project=load(args.project)
        out=dict(scope="local slice, declared initial values and independently driven Boolean ports",
                 **summary(project))
        if args.index is not None:
            if args.index not in range(len(project["cases"])):
                parser.error("Unknown case index")
            t=project["cases"][args.index]
            b=trial(t,args.view)
            out.update(index=args.index,view=args.view,decision=decision(b,len(t["targets"]),
                       "graph",args.audit,args.details))
    print(dump(out))


if __name__=="__main__":
    main()
