"""Offline feedback selection. Read a prepared bank or extract a local cross-file ST project."""
import argparse
from collections import Counter
from pathlib import Path

from ..core.data import dump
from ..networks.callgraph import Project
from ..networks.chains import signature
from ..networks.linkage import restrictions,scan
from ..networks.sim import probes
from ..networks.study import traces
from .bounded import dispatch
from .priced import total
from .retest import clocks
from .routing import verify
from .third import fallback


def local(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Supply a local project directory")
    files={}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in (".st",".scl",".tcpou",".tcgvl",".gvl",".db"):
            continue
        if len(files)>=45 or path.stat().st_size>512000:
            raise ValueError("Project exceeds intake bound of 45 files of 500 KiB each")
        files[path.relative_to(folder).as_posix()]=path.read_bytes()
    if not files:
        raise ValueError("No ST/SCL or supported TwinCAT files")
    return scan(Project(files))


def live_bank(s):
    if s["status"] not in ("initial","known"):
        raise ValueError("Preset not resolved")
    net=s["net"]
    bank={}
    excluded=[]
    for j in probes(net):
        tag=signature([j["signals"],j["times"]])
        groups=[[traces(net,dict(j,times=t)) for t in clocks(j["times"])]]
        ok,proof=restrictions(s["context"],j,groups)
        if ok:
            bank[tag]=(j,groups)
        else:
            excluded.append(dict(tag=tag,proof=proof))
    return bank,excluded


def plan(bank,width,uses=1,fee=1,depth=3,audit=False):
    if depth not in (2,3):
        raise ValueError("Choose two or three steps")
    r=(fallback(bank,width,uses,fee) if depth==3 else dispatch(bank,width,uses,fee,triples=True))
    p=r["plan"]
    if audit:
        verify(bank,width,{"selected":p})
    if p["status"]=="planned":
        r.update(total_millipoints=total(p,uses,fee),worst_path=p["path"])
        if r["choice"]=="feedback":
            r["minimum_execution_saving"]=r["features"]["fixed_floor"]-p["price"]
        tests=set(p.get("fixed",()))
        def collect(node):
            if "test" in node:
                tests.add(node["test"])
                for child in node["branches"].values():
                    collect(child)
        collect(p.get("tree",{}))
        r["actions"]={k:dict(job=bank[k.rsplit(":",1)[0]][0],mask=int(k.rsplit(":",1)[1]))
                      for k in sorted(tests)}
    else:
        p.pop("common",None)
    return r


def example(key):
    from ..audit.exp143 import banks,allowed
    for r in banks():
        if r["id"]==key:
            return allowed(r),r["width"]
    raise ValueError("Unknown archived bank")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--project",type=Path)
    mode.add_argument("--case",default="gated.ready")
    p.add_argument("--slice",help="Key from --project inspection")
    p.add_argument("--depth",type=int,choices=(2,3),default=3)
    p.add_argument("--uses",type=int,default=1)
    p.add_argument("--fee",type=int,default=1)
    p.add_argument("--audit",action="store_true",help="Replay all possible reports of the selected plan")
    args=p.parse_args()
    try:
        if args.project:
            info=local(args.project)
            if not args.slice:
                print(dump(info))
                return
            candidates=[r for r in info["slices"] if r["key"]==args.slice]
            if not candidates:
                raise ValueError("Unknown slice")
            s=candidates[0]
            bank,losses=live_bank(s)
            width=s["width"]
            origin=dict(key=s["key"],timing=s["status"],equivalent_sites=len(candidates),scope=s["context"],
                        excluded=dict(Counter(t["proof"]["reason"] for t in losses)),
                        model="local Boolean projection, Python replay only")
        else:
            if args.slice:
                raise ValueError("--slice requires --project")
            bank,width=example(args.case)
            origin=dict(case=args.case,model="archived regression, native-checked inputs")
        print(dump(dict(origin=origin,**plan(bank,width,args.uses,args.fee,args.depth,args.audit))))
    except (OSError,ValueError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
