"""Fetch an existing manifest with content verification. Never run upstream project code."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sys
import shutil
from plcbench.audit.exp203 import BASE,selected,sources
from plcbench.networks.intake import fetch,git_id

base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else BASE
cache=sources(base)
cache.mkdir(exist_ok=True,parents=True)
previous=[Path(os.environ[k]) for k in ("PLC_SEVENTH","PLC_EIGHTH","PLC_EXTRA") if k in os.environ]
rows={r["blob"]:r for r in selected(base)}


def one(r):
    path=cache/r["blob"]
    if not path.exists() and base==BASE:
        for folder in previous:
            if (folder/path.name).exists():
                shutil.copyfile(folder/path.name,path)
                break
    return fetch(r,cache) and git_id(path.read_bytes())==path.name


with ThreadPoolExecutor(10) as pool:
    print(sum(pool.map(one,rows.values())),len(rows))
