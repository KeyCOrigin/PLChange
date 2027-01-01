"""Read only the local public Git cache. No checkouts, hooks, or authored metadata in exported data."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
from plcbench.audit.exp240 import BASE,BEHAVIOR,INTENT,NOISE,SKIP
from plcbench.audit.common import jsonl
from plcbench.core.data import sha


def git(repo,*cmd):
    return subprocess.check_output(["git","-C",repo,*cmd],env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))


def collect(folder):
    repo=folder.name.replace("--","/",1)
    head=git(folder,"rev-parse","HEAD").decode().strip()
    data=git(folder,"log",head,"--no-merges","--format=%H%x09%P%x09%s","--","*.TcPOU")
    out=[]
    for line in data.decode("utf-8","replace").splitlines():
        if line.count("\t")<2:
            continue
        commit,parent,title=line.split("\t",2)
        if len(parent)!=40:
            continue
        intent=bool(INTENT.search(title))
        behavior=bool(BEHAVIOR.search(title))
        noise=bool(NOISE.search(title))
        if not intent:
            continue
        files=[]
        if behavior and not noise:
            delta=git(folder,"diff-tree","-r","--no-commit-id","--no-renames","--no-ext-diff","--diff-filter=M",
                      "--raw","--numstat","-z",parent,commit,"--","*.TcPOU").decode("utf-8","replace")
            chunks=iter(delta.rstrip("\0").split("\0"))
            objects={}
            for item in chunks:
                if item.startswith(":"):
                    path=next(chunks)
                    objects[path]=item.split()[2:4]
                elif item:
                    a,b,path=item.split("\t",2)
                    if not a.isdigit() or not b.isdigit() or SKIP.search(path):
                        continue
                    old,new=objects[path]
                    files.append(dict(path=path,before=old,after=new,plus=int(a),minus=int(b)))
        out.append(dict(repo=repo,commit=commit,parent=parent,issue=sha(title.encode()),files=files,
                        intent=intent,behavior=behavior,noise=noise))
    return dict(repo=repo,head=head),out


if __name__=="__main__":
    root=Path(os.environ["PLC239_REPOS"])
    BASE.mkdir(exist_ok=True)
    if (BASE/"history.jsonl.gz").exists():
        raise ValueError("already sealed")
    with ThreadPoolExecutor(5) as pool:
        pairs=list(pool.map(collect,sorted(p for p in root.iterdir() if (p/"HEAD").is_file())))
    jsonl(BASE/"heads.jsonl",[t for t,_ in pairs])
    jsonl(BASE/"history.jsonl.gz",[r for _,v in pairs for r in v])
