"""Cache immutable public objects from the committed intake. No upstream code execution."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
from plcbench.audit import exp173,exp177
from plcbench.audit.exp97 import check_native
from plcbench.networks.intake import fetch,git_id

exp173.verify()
check_native(exp177.BASE/"plan")
cache=Path(os.environ["PLC_SEVENTH"])
cache.mkdir(parents=True,exist_ok=True)
rows=exp177.selection()


def get(row):
    return fetch(row,cache) and git_id((cache/row["blob"]).read_bytes())==row["blob"]


with ThreadPoolExecutor(8) as pool:
    count=0
    for i,ok in enumerate(pool.map(get,rows),1):
        count+=int(ok)
        if not i%100 or i==len(rows):
            print(count,i,len(rows),flush=True)
