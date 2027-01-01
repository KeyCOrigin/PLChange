"""Freeze project-level test sources using only search metadata and Git trees."""
from collections import Counter,defaultdict
import re

from ..core.data import ROOT,sha
from .common import command,jsonl,read_rows
from .exp99 import INTAKE,EXCLUDE
from .exp111 import BASE as SECOND
from .exp122 import BASE as THIRD,split
from .exp131 import BASE as FOURTH,SKIP

BASE = ROOT/"evidence/139-projects"
LANGS = ("scl","tcpou","st")
SUFFIX = (".st",".scl",".tcgvl",".tcpou",".gvl",".db")
ENTRY = re.compile(r"(?i)main|application|global|gvl|config|program|[/_]prg|^prg|db_|_db\.")


def registered():
    _,reg,_ = split()
    owners = set()
    for folder in (INTAKE,SECOND,THIRD,FOURTH):
        for page in read_rows(folder/"index.jsonl.gz"):
            for r in page["items"]:
                reg["repos"].add(sha(r["repo"].lower().encode()))
                reg["blobs"].add(r["blob"])
                owners.add(r["repo"].split("/")[0].lower())
    return reg,owners


def valid(path,blob):
    return (path.lower().endswith(SUFFIX) and not path.startswith("/") and ".." not in path.split("/")
            and bool(re.fullmatch(r"[a-f0-9]{40}",blob)) and not (SKIP.search(path) or EXCLUDE.search(path)))


def rank(pages):
    reg,oldowners = registered()
    hits = defaultdict(set)
    log = Counter()
    for page in pages:
        for r in page["items"]:
            repo,path,blob=r["repo"],r["path"],r["blob"]
            ref = re.search(r"/blob/([a-f0-9]{40})/",r["link"])
            if (not ref or not re.fullmatch(r"[\w.-]+/[\w.-]+",repo) or r["fork"] or
                    not valid(repo+"/"+path,blob)):
                log["scope"]+=1
            elif blob in reg["blobs"] or sha(repo.lower().encode()) in reg["repos"]:
                log["earlier"]+=1
            else:
                hits[path.lower().split(".")[-1],repo,ref[1]].add(blob)
    chosen,owners,targets = set(),set(),[]
    for ext in LANGS:
        n = 0
        for (e,repo,commit),ids in sorted(hits.items(),key=lambda x:(-len(x[1]),x[0][1].lower(),x[0][2])):
            owner=repo.split("/")[0].lower()
            if e!=ext or n==40 or repo.lower() in chosen or owner in owners:
                continue
            n+=1
            owners.add(owner)
            chosen.add(repo.lower())
            targets.append(dict(repo=repo,commit=commit,ext=e,hits=sorted(ids),prior_owner=owner in oldowners))
    return targets,dict(log)


def selection():
    return read_rows(BASE/"plan/files.jsonl.gz")


def run(out):
    pages = read_rows(BASE/"index.jsonl.gz")
    trees = read_rows(BASE/"trees.jsonl.gz")
    targets,log = rank(pages)
    if len({(r["query"],r["page"]) for r in pages})!=len(pages):
        raise ValueError("Duplicate index page")
    reg,_ = registered()
    used,selected,records,tally = set(),[],[],Counter()
    for t,tree in zip(targets,trees,strict=True):
        if t!=tree["target"]:
            raise ValueError("Tree identity changed")
        files = []
        duplicates = set()
        for entry in sorted(tree["files"],key=lambda f:(f["blob"] not in t["hits"],
                                  not bool(ENTRY.search(f["path"])), f["path"])):
            blob=entry["blob"]
            if (blob in used or blob in duplicates or blob in reg["blobs"] or
                    not valid(entry["path"],blob) or not 0<entry["size"]<=512000):
                continue
            duplicates.add(blob)
            files.append({**t,**entry})
        if tree["status"]!="ok":
            why=tree["status"]
        elif len(files)<2:
            why="few_sources"
        elif tally[t["ext"]]>=20:
            why="project_cap"
        else:
            why="selected"
            tally[t["ext"]]+=1
            selected.extend(files[:45])
            used.update(x["blob"] for x in files[:45])
        records.append(dict(**t,status=why,available=len(files),cut=max(0,len(files)-45)))
    if len(used)!=len(selected) or any(sha(f["repo"].lower().encode()) in reg["repos"] for f in selected):
        raise ValueError("Source overlap")
    jsonl(out/"projects.jsonl.gz",records)
    jsonl(out/"files.jsonl.gz",selected)
    return dict(pages=len(pages),missing=36-len(pages),incomplete=sum(p["incomplete"] for p in pages),
                hits=sum(len(p["items"]) for p in pages),excluded=log,targets=len(targets),
                counts=dict(Counter(r["status"] for r in records)),groups=dict(tally),files=len(selected),
                known_owners=sum(r["prior_owner"] for r in records if r["status"]=="selected"),
                truncated_projects=sum(bool(r["cut"]) for r in records if r["status"]=="selected"))


if __name__=="__main__":
    command(run,__doc__)
