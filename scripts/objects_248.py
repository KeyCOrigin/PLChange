"""Only named immutable objects. Optional historical pair recovery from public commits."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sys
from plcbench.audit import exp240,exp247,exp248
from plcbench.audit.common import read_rows
from plcbench.audit.exp97 import check_native
from plcbench.networks.intake import fetch,git_id

exp247.verify()
if "--pairs" in sys.argv:
    cache=Path(os.environ["PLC239_PAIRS"])
    check_native(exp240.BASE/"result")
    items=[dict(repo=r["repo"],path=r["path"],commit=r[c],blob=r[k])
           for r in read_rows(exp240.BASE/"result/candidates.jsonl")
           for c,k in (("parent","before"),("commit","after"))]
else:
    cache=Path(os.environ["PLC239_NEW"])
    check_native(exp248.BASE/"plan")
    items=read_rows(exp248.BASE/"plan/selected.jsonl.gz")
cache.mkdir(exist_ok=True,parents=True)
rows={t["blob"]:t for t in items}


def one(t):
    return fetch(t,cache) and git_id((cache/t["blob"]).read_bytes())==t["blob"]


with ThreadPoolExecutor(10) as pool:
    print(sum(pool.map(one,rows.values())),len(rows))
