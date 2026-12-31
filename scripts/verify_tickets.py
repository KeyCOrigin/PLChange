"""Offline verification of historical tickets. --source replays against the original local cache."""
import argparse
from collections import Counter
from decimal import Decimal
import os
import subprocess
import sys

from plcbench.workspace import ROOT, read, write, sha
from scripts import (ticket_native, ticket_run, ticket_transfer, ticket_context, ticket_repair,
                     ticket_stress, ticket_single, ticket_budget, ticket_crosscheck, ticket_view)
from scripts.ticket_sources import CACHE, EV, ROSTER, epoch
from scripts.ticket_crosscheck import unpack

OUT=EV/"73-review"
PHASES=("63-development","65-blind","68-context","69-single","70-repair","71-transfer")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def audit(save=False):
    ticket_run.assert_frozen()
    require(ticket_transfer.fingerprint()==read(ticket_transfer.OUT/"freeze.json"),"Transfer freeze")
    summary={}
    errors=[]
    samples=[]
    for name in PHASES:
        rows=unpack(EV/name/"records.json.gz")
        seen=set()
        for row in rows:
            require(row["id"] not in seen,"Repeated record in "+name)
            seen.add(row["id"])
            for k,r in row["logs"].items():
                require(not r.get("pending") and len(k)==64,"Unresolved request")
                if "error" in r:
                    errors.append(dict(phase=name,id=row["id"],error=r["error"],request=k))
        usage=ticket_run.bill(rows)
        require(usage==read(EV/name/"report.json")["usage"],"Usage drift in "+name)
        summary[name]=usage
    seen_ids,seen_commits,seen_sources=set(),set(),set()
    for phase in ("63-development","65-blind","71-transfer"):
        folder=EV/phase
        tasks=read(folder/"intake.json")
        active=[t for t in tasks if t["reason"] in ("admitted","locate_only")]
        recs=unpack(folder/"records.json.gz")
        require([r["id"] for r in recs]==[t["id"] for t in active],"Roster mismatch")
        if phase!="71-transfer":
            ticket_run.save_check(folder,recs,False,(folder/"intake.json",folder/"census.json"))
            roster=read(ROSTER)
            for repo,issues in read(folder/"census.json").items():
                require(len(issues)==roster[repo]["closed"],"Issue census")
        for t,row in zip(active,recs,strict=True):
            require(t["id"] not in seen_ids and t["commit"] not in seen_commits,"Data leakage")
            seen_ids.add(t["id"])
            seen_commits.add(t["commit"])
            when=min(t["author_s"],t["commit_s"])
            if "opened" in t:
                when=min(when,epoch(t["opened"]))
                require(epoch(t["merged"])<=epoch(t["closed"]),"Late merge")
            else:
                require(max(t["author_s"],t["commit_s"])<=epoch(t["closed"]),"Late revision")
            require(epoch(t["created"])<=epoch(t["last"])<when,"Late issue edit")
            src={a["original"] for a in t.get("accept",[])}
            require(not src&seen_sources,"Repeated old target")
            seen_sources.update(src)
            require(bool(src)==bool(row["runs"]),"Missing attempts")
            for method,events in row["runs"].items():
                require(1<=len(events)<=3,"Action limit exceeded")
                if method.endswith("_binary"):
                    require(row["runs"][method[:-7]+"_witness"][0]==events[0],"Different first action")
            entry=dict(phase=phase,id=t["id"],issue=t["issue"],repo=t["repo"],eligible=bool(src),
                       change="https://github.com/"+t["repo"]+"/commit/"+t["commit"],
                       previous="https://github.com/"+t["repo"]+"/tree/"+t["parent"])
            if "pull" in t:
                entry["pull"]="https://github.com/"+t["repo"]+"/pull/"+str(t["pull"])
            samples.append(entry)
    count=sum(v["requests"] for v in summary.values())
    usage=dict(stages=summary,requests=count,completed=count-len(errors),errors=errors,
               billed_usd=str(sum(Decimal(v["usd"]) for v in summary.values())),
               reservations_without_receipt=str(sum(Decimal(v["reserved_usd"]) for v in summary.values())))
    seal={}
    for i in range(61,73):
        stage,=EV.glob(f"{i}-*")
        for p in sorted(stage.rglob("*")):
            if p.is_file() and not p.name.startswith(".") and p.suffix!=".md":
                seal[str(p.relative_to(EV))]=sha(p.read_bytes())
    for filename,data in [("usage.json",usage),("sources.json",samples),("seal.json",seal)]:
        out=OUT/filename
        if save:
            write(out,data)
        require(read(out)==data,filename+" changed")
    print("Stages",dict(Counter(s["phase"] for s in samples)),usage["completed"],
          "completed",len(errors),"transport failures",usage["billed_usd"],"USD")
    return usage


def sub(*args):
    env=dict(os.environ)
    env.pop("OPENROUTER_API_KEY",None)
    subprocess.run([sys.executable,"-B","-m",*args],check=True,cwd=ROOT,env=env)


def check(recent=False,source=False):
    if not __debug__:
        raise ValueError("Use Python without -O")
    os.environ.pop("OPENROUTER_API_KEY",None)
    if recent:
        sub("unittest","discover","-s","tests")
    else:
        sub("scripts.verify_history")
    audit()
    if source:
        require((CACHE/"graph").is_dir(),"Need the original .plchange-evidence/e61 source cache")
        for split in ("dev","first"):
            sub("scripts.ticket_intake",split)
            sub("scripts.ticket_run",split)
        ticket_transfer.intake()
    ticket_native.verify(source=source)
    ticket_stress.check()
    ticket_context.check(source=source)
    ticket_single.check(source=source)
    ticket_repair.check(source=source)
    ticket_transfer.check(source=source)
    ticket_budget.check(source=source)
    ticket_crosscheck.check(source=source)
    ticket_view.check()
    print("Ticket verification passed.", "Replayed local source files." if source else "Offline evidence.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recent",action="store_true",help="Skip earlier suites, keep all unit tests")
    p.add_argument("--source",action="store_true",help="Require local Git mirrors and Issue snapshots")
    a=p.parse_args()
    check(a.recent,a.source)
