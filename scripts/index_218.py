"""No code search, snippets or file bodies. Retain only public repository and tree metadata."""
import json
import subprocess
import sys
from time import sleep
from pathlib import Path
from plcbench.audit import exp217,exp218
from plcbench.audit.common import jsonl
from trees_203 import trees


def query(q,sort,page):
    opts=["gh","api","-X","GET","search/repositories","-f","q="+q+" fork:false is:public",
          "-f","per_page=100","-f",f"page={page}"]
    if sort:
        opts.extend(["-f","sort="+sort])
    for _ in range(2):
        try:
            r=json.loads(subprocess.check_output(opts,timeout=35,stderr=subprocess.DEVNULL))
            return dict(query=[q,sort,page],incomplete=r["incomplete_results"],
                        items=[dict(repo=t["full_name"],branch=t["default_branch"],fork=t["fork"],
                                    archived=t["archived"],size=t["size"]) for t in r["items"] if not t["private"]])
        except (OSError,ValueError,subprocess.SubprocessError):
            sleep(3)
    return dict(query=[q,sort,page],error=True,items=[])


if __name__=="__main__":
    exp217.verify()
    folder=Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=True)
    pages=[]
    for i,args in enumerate(exp218.QUERIES):
        file=folder/f"{i:02}.json"
        if not file.exists():
            sleep(2.1)
            file.write_text(json.dumps(query(*args)))
        pages.append(json.loads(file.read_text()))
        print(i,len(pages[-1]["items"]),flush=True)
    base=exp218.BASE
    base.mkdir(exist_ok=True)
    if (base/"index.jsonl.gz").exists():
        raise ValueError("metadata sealed")
    jsonl(base/"index.jsonl.gz",pages)
    targets=exp218.rank(pages)
    print("ranked",len(targets),flush=True)
    trees(targets,base/"trees.jsonl.gz")
