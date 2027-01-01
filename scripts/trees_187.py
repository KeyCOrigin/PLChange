"""Collect immutable PLC file names, object identifiers and sizes, without source snippets."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

from plcbench.audit.exp187 import rank,SUFFIX,PROJECT
from plcbench.audit.common import jsonl

folder=Path(sys.argv[1])
out=Path("evidence/187-intake")
out.mkdir(parents=True,exist_ok=True)
if (out/"index.jsonl.gz").exists():
    raise ValueError("index already sealed")
pages=[json.loads(f.read_text()) for f in sorted((folder/"index").glob("*.json"))]
targets,_=rank(pages)
jsonl(out/"index.jsonl.gz",pages)


def collect(t):
    url=f"repos/{t['repo']}/git/trees/{t['commit']}?recursive=1"
    path=folder/(t["repo"].replace("/","_")+t["commit"]+".json")
    if path.exists():
        return json.loads(path.read_text())
    for _ in range(2):
        try:
            raw=subprocess.check_output(["gh","api",url],timeout=36,stderr=subprocess.DEVNULL)
            tree=json.loads(raw)
        except (subprocess.SubprocessError,OSError,ValueError):
            continue
        files=[dict(blob=r["sha"],size=r.get("size",0),path=r["path"]) for r in tree["tree"]
               if r["type"]=="blob" and r["mode"] in ("100644","100755") and r["path"].lower().endswith(SUFFIX)]
        descriptors=sorted(r["path"] for r in tree["tree"] if r["type"]=="blob"
                           and r["path"].lower().endswith(PROJECT))
        rec=dict(target=t,descriptors=descriptors[:24],status="truncated" if tree["truncated"] else "ok",files=files)
        path.write_text(json.dumps(rec))
        return rec
    return dict(target=t,status="unavailable",files=[])


with ThreadPoolExecutor(4) as pool:
    jsonl(out/"trees.jsonl.gz",pool.map(collect,targets))
print(len(pages),len(targets))
