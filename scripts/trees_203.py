"""Fetch only metadata from public Git trees. Source objects fetched separately."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import json
import sys

from plcbench.audit import exp177, exp187
from plcbench.audit.common import grouped, jsonl

SUFFIX=(".tcpou",".tcgvl",".tcdut",".tctto",".plcproj",".st",".gvl",".iecst","/globalvars")


def historical():
    for src in (exp177,exp187):
        for repo,rows in grouped(src.selection(),lambda r:r["repo"]).items():
            if any(r["path"].lower().endswith(".tcpou") for r in rows):
                yield dict(repo=repo,commit=rows[0]["commit"])


def get(url):
    for _ in range(3):
        try:
            return json.loads(subprocess.check_output(["gh","api",url],timeout=45,stderr=subprocess.DEVNULL))
        except (OSError,subprocess.SubprocessError,ValueError):
            continue


def collect(t):
    t=dict(t)
    repo=t["repo"]
    if not t.get("commit"):
        ref=get(f"repos/{repo}/git/ref/heads/{t['branch']}")
        if not ref:
            return dict(**t,status="ref_missing",files=[])
        t["commit"]=ref["object"]["sha"]
    tree=get(f"repos/{repo}/git/trees/{t['commit']}?recursive=1")
    if not tree:
        return dict(**t,status="tree_missing",files=[])
    rows=[dict(blob=f["sha"],path=f["path"],size=f.get("size",0)) for f in tree["tree"]
          if f["type"]=="blob" and f["mode"] in ("100644","100755")
          and ("/"+f["path"].lower()).endswith(SUFFIX)]
    return dict(**t,status="truncated" if tree["truncated"] else "ok",files=rows)


def trees(items,out):
    if out.exists():
        raise ValueError("refusing to replace locked tree metadata")
    with ThreadPoolExecutor(6) as pool:
        rows=list(pool.map(collect,items))
    jsonl(out,rows)
    print("repos",len(rows),"with files",sum(bool(r["files"]) for r in rows),"files",sum(len(r["files"]) for r in rows))


if __name__=="__main__":
    trees(historical(),Path(sys.argv[1]))
