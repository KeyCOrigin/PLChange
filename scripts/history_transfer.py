"""Fresh source-only transfer of the frozen compact verification policy."""
import argparse
import gzip
import json
from pathlib import Path

from plcbench.active_history import Verifier,execute,handoff
from plcbench.delegate import describe,problem
from plcbench.router import Router
from plcbench.workspace import ROOT,read,write,sha,dump
from scripts.history_intake import (EV,BASE,STORE,STAGES,ROSTER,extract,blob,pull,load_pair)
from scripts.history_run import Session,note,totals,fingerprint
from scripts.history_active import measure
from scripts.history_resolution import representative

OUT = EV/"59-transfer"


def lock():
    return dict(fingerprint(),**{name:sha((ROOT/name).read_bytes()) for name in (
        "plcbench/active_history.py","scripts/history_resolution.py","scripts/history_active.py",
        "scripts/history_transfer.py","evidence/59-transfer/roster.json","evidence/59-transfer/design.md")})


def collect():
    if (OUT/"tasks.json").exists() or read(OUT/"freeze.json")!=lock():
        raise ValueError("Requires a new frozen roster")
    old = [t for folder in STAGES.values() for t in read(EV/folder/"tasks.json")]
    intake,tasks = {},[]
    for repo,rev in read(OUT/"roster.json").items():
        rows,receipt = extract(repo,rev)
        excluded = []
        for t in rows:
            if any(t["commit"]==q["commit"] or t["old"]==q["old"] for q in old+tasks):
                excluded.append(t["id"])
                continue
            pull(t)
            folder = STORE/"next"/t["id"]
            folder.mkdir(exist_ok=True,parents=True)
            for key,dest in [("parent","before"),("commit","after")]:
                (folder/(dest+".xml.gz")).write_bytes(gzip.compress(blob(repo,t[key],t["path"]),mtime=0))
            (folder/"LICENSE").write_bytes(blob(repo,rev,receipt["license_path"]))
            tasks.append(t)
        intake[repo]=dict(receipt,duplicate=excluded)
        print(repo,len(rows),len(excluded),flush=True)
    write(OUT/"intake.json",intake)
    write(OUT/"tasks.json",tasks)


def evaluate(t,router,saved):
    raw,sites,goal = load_pair("next",t)
    p = problem(sites,note(t))
    session = Session("transfer59",t["id"],router,saved)
    action,_ = session(describe(p,list(range(len(p.actions))),[],[],5,3))
    order = representative(p)
    rows = {}
    for method in ("forward","compact","reader","selective"):
        opening = action if method=="reader" or (method=="selective" and handoff(p)) else None
        rows[method] = execute(raw,p,Verifier(goal),order,"forward" if method=="forward" else "compact",opening)
    return dict(id=t["id"],repo=t["repo"],logs=session.logs,runs=rows)


def check(live=False):
    roster = read(OUT/"roster.json")
    prior = read(ROSTER)
    if (read(OUT/"freeze.json")!=lock() or set(roster)&(set(prior["previous"])|set(prior["repositories"]))
            or set(roster)!=set(read(OUT/"intake.json"))):
        raise ValueError("Transfer roster drift")
    tasks = read(OUT/"tasks.json")
    if live and (OUT/"seal.json").exists():
        raise ValueError("Already sealed")
    path = OUT/"runs.json.gz"
    if live:
        router = Router(BASE/"router","0.25")
        results = [evaluate(t,router,None) for t in tasks]
        path.write_bytes(gzip.compress(dump(results).encode(),mtime=0))
    saved = json.loads(gzip.decompress(path.read_bytes()))
    rows = [evaluate(t,None,r["logs"]) for t,r in zip(tasks,saved,strict=True)]
    if dump(rows)!=dump(saved):
        raise ValueError("Transfer replay mismatch")
    report = dict(sources=len({t["repo"] for t in tasks}),n=len(tasks),
                  usage=totals([v for r in rows for v in r["logs"].values()]))
    for method in ("forward","compact","reader","selective"):
        trials = [r["runs"][method] for r in rows]
        report[method] = dict(measure(trials),failed=[r["id"] for r in rows if r["runs"][method]["status"]!="verified"])
    if live:
        write(OUT/"report.json",report)
    seal = {p:sha((OUT/p).read_bytes()) for p in ("report.json","runs.json.gz","intake.json","tasks.json","freeze.json")}
    if live:
        write(OUT/"seal.json",seal)
    if report!=read(OUT/"report.json") or read(OUT/"seal.json")!=seal:
        raise ValueError("Transfer records drift")
    print(report)
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    for key in ("freeze","collect","live"):
        g.add_argument("--"+key,action="store_true")
    a=p.parse_args()
    if a.freeze:
        if (OUT/"freeze.json").exists():
            raise FileExistsError("Already frozen")
        write(OUT/"freeze.json",lock())
    elif a.collect:
        collect()
    else:
        check(a.live)
