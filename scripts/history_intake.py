"""Mine bounded, authentic ST changes from pinned Git history. Default is offline replay."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import gzip
import json
from pathlib import Path
import re
import subprocess
from xml.etree.ElementTree import ParseError

from plcbench.history import (catalog, choices, mutate, outputs, parse_atom, reread, scan,
                              snapshot, span, window, WIDTH)
from plcbench.workspace import ROOT, read, sha, write

EV = ROOT/"evidence"
ROSTER = EV/"50-protocol/roster.json"
STORE = ROOT/"fixtures/history50"
BASE = ROOT/".plchange-evidence/e50"
STAGES = {"dev":"51-history","first":"53-first"}


def git(repo,*args):
    return subprocess.check_output(["git","-C",BASE/"repos"/repo.replace("/","--"),*args],
                                   timeout=120)


@lru_cache(64)
def blob(repo,rev,path):
    return git(repo,"show",rev+":"+path)


def mini(line):
    line = line.split("<![CDATA[")[-1].split("]]>")[0].split("//")[0].split("(*")[0].strip()
    spec = span(line)
    if spec:
        kind,(i,j) = spec
        return (kind,re.sub(r"\s+","",line[:i]+"@"+line[j:]).upper()), line[i:j]


def candidates(repo,rev,skipped):
    data = git(repo,"log","--no-merges","--no-renames","--no-ext-diff","--no-textconv",
               "--format=@@@HISTORY@@@%H%x09%P%x09%s","--diff-filter=M","-p","-U0",rev,
               "--","*.TcPOU","*.TcGVL").decode(errors="replace")
    for block in data.split("@@@HISTORY@@@")[1:]:
        head,*files = block.split("diff --git ")
        fields = head.splitlines()[0].split("\t",2)
        if len(fields)!=3 or not re.fullmatch("[0-9a-f]{40}",fields[1]):
            continue
        commit,parent,subject = fields
        if (len(re.findall("[A-Za-z]{2,}",subject))<3 or re.search(
              r"^(?:style|format|whitespace|merge|revert|pre-commit|bump version|wip\b)",subject,re.I)):
            skipped["short_or_housekeeping_commits"]+=1
            continue
        for f in files:
            if "\n+++ b/" not in f:
                continue
            path = f.split("\n+++ b/")[1].splitlines()[0].rstrip()
            if re.search(r"test|verifier|_libs/|/libraries/|password|credential|security|interlock|safety",path,re.I):
                skipped["excluded_files"]+=1
                continue
            for chunk in re.split("^@@ ",f,flags=re.M)[1:]:
                header,*lines = chunk.splitlines()
                h = re.match(r"-(\d+)(?:,\d+)? \+(\d+)",header)
                old = [x[1:] for x in lines if x.startswith("-")]
                new = [x[1:] for x in lines if x.startswith("+")]
                if not h or not 1<=len(old)==len(new)<=8:
                    skipped["unaligned_or_large_hunks"]+=1
                    continue
                for i,(a,b) in enumerate(zip(old,new)):
                    if a.split()==b.split():
                        continue
                    left,right = mini(a),mini(b)
                    if not left or not right or left[0]!=right[0]:
                        skipped["other_statements"]+=1
                        continue
                    k = left[0][0]
                    if parse_atom(left[1],k)==parse_atom(right[1],k):
                        continue
                    yield dict(repo=repo,commit=commit,parent=parent,path=path,
                               subject=subject[:240],line=int(h[1])+i,new_line=int(h[2])+i,kind=k)


def key(s):
    return re.sub(r"\s+","",s["prefix"]+"@"+s["suffix"]).upper()


def locate(t,old,new):
    """Hidden location is used only by intake. Public side receives a preimage window."""
    k = t["kind"]
    group = [s for s in scan(old) if s["kind"]==k]
    hit = [i for i,s in enumerate(group) if s["line"]==t["line"]]
    child = [s for s in scan(new) if s["line"]==t["new_line"] and s["kind"]==k]
    if len(hit)!=1 or len(child)!=1:
        raise ValueError("missing_site")
    block,i = divmod(hit[0],WIDTH[k])
    sites = window(old,k,block)
    other = child[0]
    if key(sites[i])!=key(other):
        raise ValueError("context_change")
    # No second behavioral change among matched neighboring statements.
    peers = [s for s in scan(new) if s["kind"]==k]
    origin = peers.index(other)-i
    after = peers[origin:origin+len(sites)]
    if origin<0 or len(after)!=len(sites) or any(key(a)!=key(b) or
            (j!=i and parse_atom(a["old"],k)!=parse_atom(b["old"],k))
            for j,(a,b) in enumerate(zip(sites,after))):
        raise ValueError("other_changes_in_window")
    target = parse_atom(other["old"],k)
    options = [v for v in choices(sites[i]) if parse_atom(v,k)==target]
    if len(options)!=1:
        raise ValueError("outside_edit_grammar")
    actual = tuple(outputs(a["old"],k,b["old"]) for a,b in zip(sites,after))
    if actual==snapshot(sites):
        raise ValueError("unchanged_behavior")
    buf = mutate(old,sites[i],options[0])
    if reread(old,buf,sites,(i,options[0]))!=actual:
        raise ValueError("unreachable")
    return block,sites,actual


def extract(repo,rev):
    skip = Counter()
    paths = git(repo,"ls-tree","--name-only",rev).decode().splitlines()
    license_path = next((p for p in paths if p.lower() in ("license","license.md","license.txt")),None)
    if not license_path:
        raise ValueError("Missing notice")
    license_data = blob(repo,rev,license_path)
    if not any(token in license_data.lower() for token in (b"permission is hereby granted",b"redistribution and use")):
        raise ValueError("Check notice")
    records = []
    for t in candidates(repo,rev,skip):
        path = t["path"]
        a = blob(repo,t["parent"],path)
        b = blob(repo,t["commit"],path)
        try:
            block,sites,_ = locate(t,a,b)
            actions = catalog(sites)
            if len(actions)>192:
                raise ValueError("large_window")
        except (ValueError,ParseError,UnicodeError,KeyError) as ex:
            skip[str(ex)[:48]]+=1
            continue
        ident = sha((repo+"\n"+t["commit"]+"\n"+path+"\n"+str(t["line"])).encode())[:16]
        t.update(id=ident,block=block,old=sha(a),new=sha(b),n=len(actions),sites=len(sites),
                 license=sha(license_data),example=bool(re.search("example|demo|sample",path,re.I)))
        records.append(t)
    # Prefer nontrivial windows. Do not rank by output, model accuracy or diff direction.
    chosen = []
    while len(chosen)<5 and records:
        used = Counter(x["kind"] for x in chosen)
        r = min(records,key=lambda v:(v["n"]==1,used[v["kind"]],v["example"],v["id"]))
        chosen.append(r)
        records = [x for x in records if x["commit"]!=r["commit"] and x["old"]!=r["old"]
                   and x["subject"]!=r["subject"]]
    return chosen,dict(rejections=dict(skip),license_path=license_path,chosen=[x["id"] for x in chosen])


def pull(t):
    name = BASE/"pulls"/(t["commit"]+".json")
    name.parent.mkdir(exist_ok=True)
    if not name.exists():
        path = f'repos/{t["repo"]}/commits/{t["commit"]}/pulls'
        rows = json.loads(subprocess.check_output(["gh","api",path],timeout=35))
        options = [p for p in rows if p["merged_at"] and p["base"]["repo"]["full_name"].lower()==t["repo"].lower()]
        p = min(options,key=lambda z:z["number"]) if options else None
        write(name,dict(number=p["number"],title=p["title"][:220]) if p else None)
    t["pull"] = read(name)


def collect(split):
    out = EV/STAGES[split]
    out.mkdir(exist_ok=True)
    if (out/"tasks.json").exists():
        raise FileExistsError("Intake already recorded")
    repos = read(ROSTER)["repositories"]
    tasks,receipts = [],{}
    for name,info in repos.items():
        if info["split"]!=split:
            continue
        rows,receipts[name] = extract(name,info["rev"])
        tasks.extend(rows)
        print(name,len(rows),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(pull,tasks))
    for t in tasks:
        repo = t["repo"]
        folder = STORE/split/t["id"]
        folder.mkdir(parents=True,exist_ok=True)
        for key,dest in [("parent","before"),("commit","after")]:
            (folder/(dest+".xml.gz")).write_bytes(gzip.compress(blob(repo,t[key],t["path"]),mtime=0))
        (folder/"LICENSE").write_bytes(blob(repo,repos[repo]["rev"],receipts[repo]["license_path"]))
    write(out/"intake.json",receipts)
    write(out/"tasks.json",tasks)


def load_pair(split,t):
    p = STORE/split/t["id"]
    a,b = [gzip.decompress((p/(name+".xml.gz")).read_bytes()) for name in ("before","after")]
    if (sha(a),sha(b),sha((p/"LICENSE").read_bytes()))!=(t["old"],t["new"],t["license"]):
        raise ValueError("File drift")
    block,sites,actual = locate(t,a,b)
    if (t["block"],t["n"],t["sites"])!=(block,len(catalog(sites)),len(sites)):
        raise ValueError("Window drift")
    return a,sites,actual


def check(split):
    repos = read(ROSTER)
    names = {k for k,v in repos["repositories"].items() if v["split"]==split}
    out = EV/STAGES[split]
    intake,tasks = read(out/"intake.json"),read(out/"tasks.json")
    if not tasks or set(intake)!=names or names&set(repos["previous"]):
        raise ValueError("Source cohort changed")
    if split=="first":
        dev = read(EV/STAGES["dev"]/"tasks.json")
        if {t["old"] for t in dev}&{t["old"] for t in tasks}:
            raise ValueError("Identical preimage across splits")
    if len({t["commit"] for t in tasks})!=len(tasks):
        raise ValueError("Duplicate commit")
    for t in tasks:
        if t["id"] not in intake[t["repo"]]["chosen"]:
            raise ValueError("Missing receipt")
        load_pair(split,t)
    print(split,len(tasks),"edits",len({t["repo"] for t in tasks}),"sources",
          Counter(t["kind"] for t in tasks),sum(bool(t["pull"]) for t in tasks),"PRs",
          sum(t["n"]==1 for t in tasks),"single-choice")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split",choices=STAGES)
    p.add_argument("--collect",action="store_true")
    args = p.parse_args()
    if args.collect:
        collect(args.split)
    check(args.split)
