"""Recover pre-fix Issue provenance without putting upstream sources into Git."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import argparse
import json
import re
import subprocess

from plcbench.workspace import ROOT, read, write, sha, dump

CACHE = ROOT/".plchange-evidence/e61"
EV = ROOT/"evidence"
ROSTER = EV/"61-protocol/roster.json"
EXT = (".tcpou",".tcgvl",".tcdut")
GRAPH = """query($org:String!, $repo:String!, $pos:String){repository(owner:$org,name:$repo){
 issues(last:40,states:CLOSED,before:$pos){pageInfo{hasPreviousPage startCursor} nodes{
 number createdAt lastEditedAt closedAt title body
 timelineItems(last:30,itemTypes:[CLOSED_EVENT,REFERENCED_EVENT,CROSS_REFERENCED_EVENT,RENAMED_TITLE_EVENT]){nodes{
 __typename ... on ClosedEvent{closer{__typename ... on Commit{oid} ... on PullRequest{number}}}
 ... on RenamedTitleEvent{createdAt}
 ... on ReferencedEvent{commit{oid}}
 ... on CrossReferencedEvent{source{__typename ... on PullRequest{number repository{nameWithOwner}}}}
 }}}}}}"""


def repo(r):
    return CACHE/"repos"/r.replace("/","--")


def git(r,*args):
    return subprocess.check_output(["git","--no-replace-objects",*args],cwd=repo(r))


def graph(r):
    return CACHE/"graph"/(r.replace("/","--")+".json")


def acquire(r):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+",r) or ".." in r:
        raise ValueError("Bad repository")
    if not repo(r).exists():
        repo(r).parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(["git","clone","--bare","https://github.com/"+r+".git",repo(r)],check=True)
    if graph(r).exists():
        return
    org,name = r.split("/")
    opts,rows = [],[]
    while True:
        data = subprocess.check_output(["gh","api","graphql","-f","query="+GRAPH,
                                      "-f","org="+org,"-f","repo="+name,*opts])
        result = json.loads(data)["data"]["repository"]["issues"]
        rows.extend(result["nodes"])
        if not result["pageInfo"]["hasPreviousPage"]:
            break
        opts = ["-f","pos="+result["pageInfo"]["startCursor"]]
    graph(r).parent.mkdir(parents=True,exist_ok=True)
    write(graph(r),rows)


def source(path):
    return (path.lower().endswith(EXT) and not re.search(r"(?i)(^|[/_.-])(?:tests?|tcunit)|tests?[/_.-]",path)
            and not re.search(r"[\x00-\x1f]|(^|/)\.\.(/|$)",path))


def note(i):
    return i["title"].strip()+"\n"+(i["body"] or "").strip()


def epoch(s):
    return int(datetime.fromisoformat(s.replace("Z","+00:00")).timestamp())


def history(r,head):
    commits = {}
    for line in git(r,"log","--no-merges","--format=%H %P %at %ct",head).decode().splitlines():
        fields = line.split()
        if len(fields)==4:
            oid,parent,a,c = fields
            commits[oid] = (parent,int(a),int(c))
    return commits


def provenance(r,i,commits):
    links = i["timelineItems"]["nodes"]
    last = max([i["createdAt"],i["lastEditedAt"] or ""]+[e["createdAt"] for e in links
               if e["__typename"]=="RenamedTitleEvent"])
    info = dict(number=i["number"],created=i["createdAt"],edited=i["lastEditedAt"],last=last,
                closed=i["closedAt"],note_sha=sha(note(i).encode()))
    if not (i["body"] or "").strip() or len(links)>=30:
        return info,[],"no_body_or_truncated"
    ids = {(e.get("commit") or e.get("closer") or {}).get("oid") for e in links}
    pairs = sorted(((v[2],k) for k,v in commits.items() if k in ids))
    if not pairs:
        return info,[],"no_direct_revision"
    good = []
    for _,oid in pairs:
        parent,a,c = commits[oid]
        if not epoch(last)<min(a,c) or max(a,c)>epoch(i["closedAt"]):
            continue
        before = git(r,"diff-tree","--no-commit-id","-r","--no-renames","--diff-filter=M","--name-only",
                     "-z",parent,oid).decode().split("\0")
        paths = sorted(p for p in before if source(p))
        if paths:
            subject=git(r,"show","-s","--format=%s",oid).decode()
            direct=bool(re.search(r"(?i)(?<![\w/])(?:"+re.escape(r.split("/")[1])+r")?#"+str(i["number"])+r"\b",subject))
            good.append(dict(info,repo=r,commit=oid,parent=parent,author_s=a,commit_s=c,paths=paths,direct=direct))
    return info,good,("no_prior_ticket_or_modified_source" if not good else "linked")


def linked(split):
    result,log = [],{}
    for r,m in read(ROSTER).items():
        if m["split"]!=split:
            continue
        commits = history(r,m["head"])
        issues = sorted(read(graph(r)),key=lambda i:i["number"])
        seen = {}
        rows = []
        for i in issues:
            info,options,status = provenance(r,i,commits)
            if options:
                t=max(options,key=lambda x:x["direct"])
                oid=t["commit"]
                if oid in seen and (not t["direct"] or seen[oid]["direct"]):
                    status="same_commit"
                else:
                    if oid in seen:
                        for earlier in rows:
                            if earlier.get("commit")==oid:
                                earlier["status"]="same_commit"
                    seen[oid]=t
                info=dict(t)
            rows.append(dict(info,status=status))
        log[r] = rows
        result.extend(sorted(seen.values(),key=lambda t:t["number"]))
        print(r,len(rows),dict(Counter(x["status"] for x in rows)))
    return result,log


def tree(r,rev):
    paths = [p for p in git(r,"ls-tree","-r","-z","--name-only",rev).decode().split("\0") if source(p)]
    batch = "".join(rev+":"+p+"\n" for p in paths)
    raw = subprocess.check_output(["git","cat-file","--batch"],input=batch.encode(),cwd=repo(r))
    pos = 0
    mapping = {}
    for p in paths:
        end = raw.index(b"\n",pos)
        _,kind,n = raw[pos:end].split()
        if kind!=b"blob":
            raise ValueError("Unexpected source type")
        pos=end+1
        mapping[p]=raw[pos:pos+int(n)]
        pos+=int(n)+1
    if pos!=len(raw):
        raise ValueError("Extra source data")
    return mapping


def issue(t):
    row, = [i for i in read(graph(t["repo"])) if i["number"]==t["number"]]
    if sha(note(row).encode())!=t["note_sha"]:
        raise ValueError("Issue edited since intake")
    return note(row)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("split",choices=["dev","first"])
    p.add_argument("--fetch",action="store_true")
    args=p.parse_args()
    if args.fetch:
        for r,m in read(ROSTER).items():
            if m["split"]==args.split:
                acquire(r)
    rows,log=linked(args.split)
    write(CACHE/(args.split+"-linked.json"),rows)
    write(CACHE/(args.split+"-census.json"),log)
    print(len(rows),"linked revisions")
