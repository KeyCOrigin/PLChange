"""Prospective issue-level transfer on previously screened repositories, with no model calls."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess

from plcbench.issue_st import aligned
from plcbench.ticket_context import review
from plcbench.ticket_repair import meta
from scripts.ticket_crosscheck import pack, unpack
from scripts.ticket_intake import clean, workspace, code
from scripts.ticket_methods import run
from scripts.ticket_perturb import mask
from scripts.ticket_run import CACHE, EV, ROOT, read, write, sha, dump, project_for, assert_frozen
from scripts.ticket_sources import GRAPH, graph, history, note, provenance, repo, git
from scripts.ticket_transfer import candidate, lookup

OUT=EV/"80-transfer"
ROSTER=OUT/"roster.json"
PRIVATE=CACHE/"holdout80"
MODES=("baseline","methods","no_text","old_operands")


def fingerprint():
    assert_frozen()
    files=("plcbench/ticket_context.py","plcbench/ticket_repair.py","scripts/ticket_methods.py",
           "scripts/ticket_perturb.py","scripts/ticket_holdout.py","scripts/ticket_transfer.py",
           "scripts/ticket_repair.py","evidence/80-transfer/roster.json","evidence/80-transfer/design.md",
           "evidence/64-routing/freeze.json")
    return {p:sha((ROOT/p).read_bytes()) for p in files}


def ids(i,r):
    return {e["source"]["number"] for e in i["timelineItems"]["nodes"]
            if e.get("source",{}).get("repository",{}).get("nameWithOwner")==r}


def fetch(r):
    path=repo(r)
    if not path.exists():
        old=ROOT/".plchange-evidence/e50/repos"/path.name
        origin=str(old) if old.exists() else "https://github.com/"+r+".git"
        subprocess.run(["git","clone","-q","--bare",origin,path],check=True)
    PRIVATE.mkdir(exist_ok=True,parents=True)
    graph(r).parent.mkdir(exist_ok=True,parents=True)
    if not graph(r).exists():
        org,name=r.split("/")
        resp=subprocess.check_output(["gh","api","graphql","-f","query="+GRAPH,
                                      "-f","org="+org,"-f","repo="+name])
        write(graph(r),json.loads(resp)["data"]["repository"]["issues"]["nodes"])
    issues=read(graph(r))
    dest=PRIVATE/(path.name+".json")
    if not dest.exists():
        write(dest,lookup(r,sorted({n for t in issues for n in ids(t,r)})))
    print(r,len(issues),flush=True)


def links(r,rev):
    commits=history(r,rev)
    pulls=read(PRIVATE/(repo(r).name+".json"))
    log={}
    rows=[]
    issues=read(graph(r))
    if len(issues)>40:
        raise ValueError("Source limit")
    for i in issues:
        uid=str(i["number"])
        if re.search("security|password|authenticat|credential|injection|exploit",i["title"],re.I):
            log[uid]="unrelated"
            continue
        try:
            clean(note(i))
        except ValueError:
            log[uid]="sensitive"
            continue
        _,opts,why=provenance(r,i,commits)
        log[uid]=why if why!="linked" else "no_direct_link"
        if why=="no_body_or_truncated":
            continue
        choices=[t for t in opts if t["direct"]]
        for n in sorted(ids(i,r)):
            other=candidate(r,i,pulls.get(str(n)),rev)
            if isinstance(other,dict):
                choices.append(other)
        if choices:
            target=min(choices,key=lambda t:("pull" in t,t["commit_s"]))
            target.update(id=code(target),issue=f'https://github.com/{r}/issues/{uid}')
            rows.append(target)
    return log,rows


def intake(save=False):
    prior=[t for stage in ("51-history","53-first","59-transfer") for t in read(EV/stage/"tasks.json")]
    oldfiles={t["old"] for t in prior}
    used={t["commit"] for t in prior}
    tasks=[]
    census={}
    for r,rev in read(ROSTER).items():
        log,options=links(r,rev)
        freq=Counter(t["commit"] for t in options)
        n=0
        for t in sorted(options,key=lambda u:(u["created"],u["number"])):
            key=str(t["number"])
            if freq[t["commit"]]>1 or t["commit"] in used:
                log[key]="shared_commit"
                continue
            files,old,g,targets=workspace(t)
            if not g:
                log[key]="no_aligned_expression"
                continue
            hashes={sha(old[files[int(f[:-4])]]) for f,l in g}
            if hashes & oldfiles:
                log[key]="seen_source"
                continue
            if n>=3:
                log[key]="cap"
                continue
            accept=[]
            for (fn,line),goal in g.items():
                ix=int(fn[:-4])
                path=files[ix]
                ref=git(r,"show",t["commit"]+":"+path)
                x,y=next((x,y) for x,y,_ in aligned(old[path],ref) if x.line==line)
                accept.append(dict(file=ix,line=line,original=sha(old[path]),target=sha(targets[(fn,line)].encode()),
                                   grid=sha(dump(goal).encode()),n=len(goal["rows"]),
                                   flags=review(path,old[path],ref,x,y)["flags"],scalar=not goal["variables"]))
            t.update(accept=accept,reason="admitted",files=len(files),
                     manifest=sha(dump({p:sha(old[p]) for p in files}).encode()))
            tasks.append(t)
            n+=1
            used.add(t["commit"])
            oldfiles.update(hashes)
            log[key]="admitted"
        census[r]=log
    for fn,data in [("intake",tasks),("census",census)]:
        path=OUT/(fn+".json")
        if save:
            if path.exists():
                raise FileExistsError("Intake is already pinned")
            write(path,data)
        if read(path)!=data:
            raise ValueError("Intake drift")
    print("Issues",Counter(v for log in census.values() for v in log.values()),
          "eligible",Counter(t["repo"] for t in tasks))
    return tasks


def evaluate(t,base):
    p,old,g,text=project_for(t)
    (f,n)=next(iter(g))
    known=meta(next(s.text for s in p.sites[int(f[:-4])] if s.line==n))[1]
    runs={}
    for m in MODES:
        release=None
        if m=="old_operands":
            release=lambda point:mask(m,known,point)
        runs[m]=run(p,old,g,text,base/t["id"]/m,m,release=release)
    return dict(id=t["id"],flags=any(i["flags"] for i in t["accept"]),multi=len(g)>1,runs=runs)


def check(source=False,save=False):
    if fingerprint()!=read(OUT/"freeze.json"):
        raise ValueError("Policy drift")
    path=OUT/"records.json.gz"
    tasks=read(OUT/"intake.json")
    if save or source:
        if save and path.exists():
            raise FileExistsError("First runs are sealed")
        with TemporaryDirectory() as d:
            rows=[evaluate(t,PRIVATE/"episodes" if save else Path(d)) for t in tasks]
    else:
        rows=unpack(path)
    if [r["id"] for r in rows]!=[t["id"] for t in tasks]:
        raise ValueError("Incomplete study")
    report=dict(n=len(rows),repositories=len({t["repo"] for t in tasks}),
                reviewed=[r["id"] for r in rows if r["flags"]],multiple=[r["id"] for r in rows if r["multi"]],
                issues=sum(len(x) for x in read(OUT/"census.json").values()),arms={})
    for mode in MODES:
        ok=[r["id"] for r in rows if r["runs"][mode][-1].get("result")=="passed"]
        report["arms"][mode]=dict(passed=ok,failed=[r["id"] for r in rows if r["id"] not in ok],
                single_unflagged=[r["id"] for r in rows if r["id"] in ok and not (r["flags"] or r["multi"])],
                writes=sum("digest" in e for r in rows for e in r["runs"][mode]))
    if save:
        pack(path,rows)
        write(OUT/"report.json",report)
    if dump(unpack(path))!=dump(rows) or read(OUT/"report.json")!=report:
        raise ValueError("New ticket mismatch")
    print(report["issues"],report["n"],report["repositories"],{k:len(v["passed"]) for k,v in report["arms"].items()})
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    opts=p.add_mutually_exclusive_group()
    for action in ("freeze","collect","run","source"):
        opts.add_argument("--"+action,action="store_true")
    args=p.parse_args()
    if args.freeze:
        if (OUT/"freeze.json").exists():
            raise FileExistsError("Already frozen")
        write(OUT/"freeze.json",fingerprint())
    elif args.collect:
        if read(OUT/"freeze.json")!=fingerprint():
            raise ValueError("Must freeze first")
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(fetch,read(ROSTER)))
        intake(True)
    else:
        if args.source:
            intake()
        check(args.source,args.run)
