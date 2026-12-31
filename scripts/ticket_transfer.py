"""New issue split via PR ancestry. This split shares organizations and repositories with Exp65."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from scripts.ticket_intake import clean,workspace
from scripts.ticket_sources import graph,git,note,epoch,source
from scripts.ticket_run import (CACHE,EV,ROOT,STAGES,ROSTER,Session,Router,project_for,episode,
                                read,write,dump,sha,assert_frozen,stats,bill)
from scripts.ticket_repair import repair
from plcbench.issue_st import check_patch

OUT=EV/"71-transfer"
FILES=("scripts/ticket_transfer.py","scripts/ticket_repair.py","plcbench/ticket_repair.py",
       "evidence/71-transfer/design.md","evidence/65-blind/intake.json","evidence/64-routing/freeze.json")


def fingerprint():
    assert_frozen()
    return {p:sha((ROOT/p).read_bytes()) for p in FILES}


def referenced(r):
    excluded={t["number"] for t in read(STAGES["first"]/"intake.json") if t["repo"]==r}
    pairs=[]
    for i in read(graph(r)):
        if not i["body"] or i["number"] in excluded or len(i["timelineItems"]["nodes"])>=30:
            continue
        for event in i["timelineItems"]["nodes"]:
            s=event.get("source",{})
            if s.get("repository",{}).get("nameWithOwner")==r:
                pairs.append((i,s["number"]))
    return pairs


def lookup(r,numbers):
    org,name=r.split("/")
    result={}
    for start in range(0,len(numbers),15):
        ids=numbers[start:start+15]
        pieces=["pr%d:pullRequest(number:%d){number createdAt mergedAt title body mergeCommit{oid} "
                "commits(first:100){totalCount nodes{commit{authoredDate committedDate}}}}"%(i,i) for i in ids]
        query='query {repository(owner:"'+org+'",name:"'+name+'"){'+ " ".join(pieces)+'}}'
        res=subprocess.check_output(["gh","api","graphql","-f","query="+query])
        for item in json.loads(res)["data"]["repository"].values():
            if item is not None:
                result[str(item["number"])]=item
    return result


def fetch():
    if read(OUT/"freeze.json")!=fingerprint():
        raise ValueError("Missing freeze")
    for r,m in read(ROSTER).items():
        if m["split"]!="first":
            continue
        dest=CACHE/("pr-"+r.replace("/","--")+".json")
        if not dest.exists():
            numbers=sorted({n for i,n in referenced(r)})
            write(dest,lookup(r,numbers))
        print(r,len(read(dest)),flush=True)


def candidate(r,i,pr,head):
    title=i["title"]
    if re.search("security|password|authenticat|credential|injection|exploit",title,re.I):
        return "unrelated"
    try:
        clean(note(i))
    except ValueError:
        return "sensitive"
    if not pr or not pr.get("mergeCommit") or not pr["mergedAt"]:
        return "unmerged"
    pat=r"(?i)(?<![\w/])(?:"+re.escape(r.split("/")[1])+r")?#"+str(i["number"])+r"\b"
    if not re.search(pat,pr["title"]+"\n"+(pr["body"] or "")):
        return "indirect"
    timeline=i["timelineItems"]["nodes"]
    last=max([i["createdAt"],i["lastEditedAt"] or ""]+[e["createdAt"] for e in timeline
                                                       if e["__typename"]=="RenamedTitleEvent"])
    commits=[n["commit"] for n in pr["commits"]["nodes"]]
    if not commits or len(commits)!=pr["commits"]["totalCount"]:
        return "truncated"
    a=min(epoch(c["authoredDate"]) for c in commits)
    c=min(epoch(c["committedDate"]) for c in commits)
    if not epoch(last)<min(a,c,epoch(pr["createdAt"])) or pr["mergedAt"]>i["closedAt"]:
        return "chronology"
    oid=pr["mergeCommit"]["oid"]
    if not re.fullmatch("[0-9a-f]{40}",oid):
        return "revision"
    revs=git(r,"rev-list",head).decode().split()
    if oid not in revs:
        return "unreachable"
    parent=git(r,"rev-parse",oid+"^1").decode().strip()
    paths=sorted(p for p in git(r,"diff-tree","--no-commit-id","-r","--no-renames","--diff-filter=M",
                                "--name-only","-z",parent,oid).decode().split("\0") if source(p))
    if not paths:
        return "no_modified_source"
    return dict(id=r.replace("/","--")+"-"+str(i["number"]),number=i["number"],repo=r,
                created=i["createdAt"],edited=i["lastEditedAt"],closed=i["closedAt"],last=last,
                author_s=a,commit_s=c,pull=pr["number"],opened=pr["createdAt"],merged=pr["mergedAt"],
                issue=f'https://github.com/{r}/issues/{i["number"]}',note_sha=sha(note(i).encode()),
                parent=parent,commit=oid,paths=paths)


def intake(save=False):
    if read(OUT/"freeze.json")!=fingerprint():
        raise ValueError("Policy drift")
    prior=[t for stage in STAGES.values() for t in read(stage/"intake.json")]
    oldhash={a["original"] for t in prior for a in t.get("accept",[])}
    oids={t["commit"] for t in prior}
    log=[]
    tasks=[]
    for r,m in read(ROSTER).items():
        if m["split"]!="first":
            continue
        pulls=read(CACHE/("pr-"+r.replace("/","--")+".json"))
        options=[]
        for i,n in referenced(r):
            v=candidate(r,i,pulls.get(str(n)),m["head"])
            line=dict(repo=r,number=i["number"],pr=n)
            if type(v) is str:
                log.append(dict(line,status=v))
            else:
                options.append(v)
        seen=set()
        for t in sorted(options,key=lambda t:(t["merged"],t["number"])):
            line=dict(repo=r,number=t["number"],pr=t["pull"])
            if len({u["number"] for u in options if t["commit"]==u["commit"]})>1:
                log.append(dict(line,status="multiple_issues"))
                continue
            if t["commit"] in oids or t["number"] in seen:
                log.append(dict(line,status="used"))
                continue
            files,old,goals,targets=workspace(t)
            accepted=[]
            with TemporaryDirectory() as d:
                for (fn,n),expr in targets.items():
                    ix=int(fn.split(".")[0])
                    buf=old[files[ix]]
                    result=check_patch(buf,Path(d)/fn,n,expr,goals)
                    if result["bad"]:
                        raise ValueError("Reference rejected")
                    g=goals[(fn,n)]
                    accepted.append(dict(file=ix,line=n,n=result["checked"],original=sha(buf),
                                         scalar=not g["variables"],oracle=sha(dump(g).encode())))
            if any(a["original"] in oldhash for a in accepted):
                log.append(dict(line,status="duplicate_source"))
                continue
            t.update(manifest=sha(dump({p:sha(old[p]) for p in files}).encode()),accept=accepted,
                     files=len(files),reason="admitted" if accepted else "locate_only")
            tasks.append(t)
            log.append(dict(line,status=t["reason"]))
            oldhash.update(a["original"] for a in accepted)
            seen.add(t["number"])
            oids.add(t["commit"])
    for name,rows in [("intake",tasks),("links",log)]:
        path=OUT/(name+".json")
        if save:
            if path.exists():
                raise ValueError("Locked")
            write(path,rows)
        if rows!=read(path):
            raise ValueError("Intake changed")
    print("Links",Counter(x["status"] for x in log),"tasks",len(tasks),Counter(t["repo"] for t in tasks))
    return tasks


def trial(t,base,router,saved):
    p,old,goals,text=project_for(t)
    ix=p.rank(text,[])[0]
    session=Session("transfer/"+t["id"],router,saved,unwrap=True)
    act,key=session.ask(p.locator(text,[]),True)
    locator=act.get("file",-1)
    gate=any(re.search(r"(?i)(?<!\w)"+re.escape(name)+r"(?!\w)",text) for name in p.names)
    data=dict(id=t["id"],truth=[p.files.index(path) for path in t["paths"]],model=locator,local=ix,gate=gate,
              selected=locator if gate else ix,logs=session.logs,request=key,runs={})
    if goals:
        dest=base/t["id"]
        for method in ("local","agent","write"):
            for signal in ("binary","witness"):
                tag=method+"_"+signal
                data["runs"][tag]=episode(p,old,goals,text,method,signal,session,dest/tag)
        for arm in ("preflight","probe","model_after","model_first","local_first"):
            data["runs"][arm]=repair(arm,p,old,goals,text,session,data["runs"],dest/arm)
    return data


def summarize(rows):
    hits={k:[r["id"] for r in rows if r[k] in r["truth"]] for k in ("model","local","selected")}
    trials=[r for r in rows if r["runs"]]
    methods={}
    for k in trials[0]["runs"] if trials else []:
        v={r["id"]:r["runs"][k] for r in trials}
        passed=[i for i,e in v.items() if e[-1].get("result")=="passed"]
        events=[e for seq in v.values() for e in seq]
        methods[k]=dict(passed=passed,failed=sorted(set(v)-set(passed)),
            first=sum(len(v[i])==1 for i in passed),by_two=sum(len(v[i])<=2 for i in passed),
            attempts=len(events),writes=sum("digest" in e for e in events),
            calls=sum(len(e["calls"]) if isinstance(e.get("calls"),list) else e.get("calls",0) for e in events))
    return dict(n=len(rows),n_edits=len(trials),hits=hits,usage=bill(rows),selected_calls=sum(r["gate"] for r in rows),
                methods=methods)


def check(live=False,source=False):
    if read(OUT/"freeze.json")!=fingerprint():
        raise ValueError("Transfer drift")
    path=OUT/"records.json.gz"
    if live and path.exists():
        raise ValueError("Already saved")
    rows=[] if live else json.loads(gzip.decompress(path.read_bytes()))
    if source or live:
        tasks=read(OUT/"intake.json")
        by_id={r["id"]:r["logs"] for r in rows}
        router=Router(CACHE/"transfer-ledger","0.65") if live else None
        with TemporaryDirectory() as d:
            base=CACHE/"episodes/transfer" if live else Path(d)
            def run(t):
                row=trial(t,base,router,by_id.get(t["id"]))
                if live:
                    print(row["id"],len(row["logs"]),flush=True)
                return row
            with ThreadPoolExecutor(4) as pool:
                rows=list(pool.map(run,tasks))
    report=summarize(rows)
    if live:
        path.write_bytes(gzip.compress(dump(rows).encode(),mtime=0))
        write(OUT/"report.json",report)
    if read(OUT/"report.json")!=report or gzip.decompress(path.read_bytes()).decode()!=dump(rows):
        raise ValueError("Transfer mismatch")
    print(report["n"],report["n_edits"],{k:len(v) for k,v in report["hits"].items()},report["selected_calls"])
    print({k:len(v["passed"]) for k,v in report["methods"].items()})
    print(report["usage"])
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    for action in ("freeze","collect","source","live"):
        g.add_argument("--"+action,action="store_true")
    a=p.parse_args()
    if a.freeze:
        path=OUT/"freeze.json"
        if path.exists():
            raise FileExistsError("Frozen")
        write(path,fingerprint())
    elif a.collect:
        fetch()
        intake(True)
    else:
        check(a.live,a.source)
