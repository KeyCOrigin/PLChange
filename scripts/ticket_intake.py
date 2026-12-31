"""Prepare issue records, validate both sides of the independently held change."""
from collections import Counter
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from scripts.ticket_sources import (CACHE,EV,ROSTER,linked,issue,tree,git,epoch,write,read,sha,dump)
from plcbench.issue_st import aligned,scan,check_patch

STAGES={"dev":EV/"63-development","first":EV/"65-blind"}
SENSITIVE=re.compile(r"(?i)(?:sk-or-\w+-|github_pat_|gh[pousr]_\w{15}|bearer\s+[\w.-]{20}|private key-----|"
                     r"password\s*:?=\s*['" + '"' + r"]\w{4})")


def clean(msg):
    if SENSITIVE.search(msg):
        raise ValueError("Sensitive text refused")
    return re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b","[redacted]",msg).strip()


def code(t):
    return t["repo"].replace("/","--")+"-"+str(t["number"])


def workspace(t):
    before=tree(t["repo"],t["parent"])
    files=sorted(before)
    goals,targets={},{}
    for p in t["paths"]:
        if p not in files:
            raise ValueError("Missing old file")
        ix=files.index(p)
        new=git(t["repo"],"show",t["commit"]+":"+p)
        for original,fixed,oracle in aligned(before[p],new):
            key=(str(ix)+".xml",original.line)
            goals[key]=oracle
            targets[key]=fixed.text
    return files,before,goals,targets


def evaluate(t):
    note=issue(t)
    item=dict(id=code(t),issue="https://github.com/"+t["repo"]+"/issues/"+str(t["number"]),
              **t)
    if re.search(r"security|password|authenticat|credential|injection|exploit",note.splitlines()[0],re.I):
        return dict(item,reason="unrelated_or_sensitive")
    try:
        clean(note)
    except ValueError:
        return dict(item,reason="sensitive_note")
    if epoch(t["last"])>=min(t["commit_s"],t["author_s"]) or t["commit_s"]>epoch(t["closed"]):
        raise ValueError("Bad ordering")
    rows=read(CACHE/(next(m["split"] for r,m in read(ROSTER).items() if r==t["repo"])+"-census.json"))
    if any(r.get("commit")==t["commit"] and r["number"]!=t["number"] and r["direct"]
           for r in rows[t["repo"]]):
        return dict(item,reason="multiple_issues")
    files,old,goals,targets=workspace(t)
    item.update(files=len(files),manifest=sha(dump({p:sha(old[p]) for p in files}).encode()),
                chars=len(note),sites=sum(len(scan(old[p])) for p in files))
    if not t["direct"]:
        return dict(item,reason="indirect_only")
    evidence=[]
    with TemporaryDirectory() as tmp:
        for (filename,line),target in targets.items():
            ix=int(filename.split(".")[0])
            buf=old[files[ix]]
            result=check_patch(buf,Path(tmp)/filename,line,target,goals)
            oracle=goals[(filename,line)]
            different=sum(a!=b for x,a,b in oracle["rows"])
            if result["bad"] or not different:
                raise ValueError("Reference or negative control failed")
            evidence.append(dict(file=ix,line=line,n=result["checked"],changed=different,
                                 original=sha(buf),oracle=sha(dump(oracle).encode()),
                                 target_sha=sha(target.encode()),scalar=not oracle["variables"]))
    item.update(accept=evidence)
    return dict(item,reason="admitted" if evidence else "locate_only")


def prepare(split,save=False):
    tasks,log=linked(split)
    write(CACHE/(split+"-census.json"),log)
    out=STAGES[split]
    if (out/"intake.json").exists() and save:
        raise FileExistsError("Do not replace a registered intake")
    past=set()
    if split=="first":
        for t in read(STAGES["dev"]/"intake.json"):
            past.update(a["original"] for a in t.get("accept",[]))
    entries=[]
    for t in tasks:
        row=evaluate(t)
        if any(a["original"] in past for a in row.get("accept",[])):
            row["reason"]="duplicate_source"
        if row["reason"]=="admitted":
            past.update(a["original"] for a in row["accept"])
        entries.append(row)
    if save:
        out.mkdir(exist_ok=True,parents=True)
        write(out/"intake.json",entries)
        write(out/"census.json",log)
    if read(out/"intake.json")!=entries or read(out/"census.json")!=log:
        raise ValueError("Source drift")
    print(split,len(entries),Counter(t["reason"] for t in entries))
    for t in entries:
        if t["reason"]=="admitted":
            print(t["id"],t["files"],t["sites"],len(t["accept"]))
    return entries


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("split",choices=STAGES)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    if args.split=="first":
        from scripts.ticket_run import assert_frozen
        assert_frozen()
    prepare(args.split,args.save)
