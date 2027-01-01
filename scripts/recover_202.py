"""Recover only locked public objects. Never execute the inputs. Existing objects must match."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
from plcbench.audit import exp203,exp218,exp227,exp229,exp232
from plcbench.audit.common import read_rows
from plcbench.networks.intake import fetch,git_id


def recover(rows,folder):
    folder.mkdir(parents=True,exist_ok=True)
    lookup={r["blob"]:r for r in rows}
    def ensure(r):
        if not (re.fullmatch(r"[0-9a-f]{40}",r["blob"]) and re.fullmatch(r"[0-9a-f]{40}",r["commit"])
                and re.fullmatch(r"[\w.-]+/[\w.-]+",r["repo"]) and ".." not in Path(r["path"]).parts):
            raise ValueError("invalid manifest")
        p=folder/r["blob"]
        if p.is_symlink() or not fetch(r,folder) or git_id(p.read_bytes())!=r["blob"]:
            return r["blob"]
    with ThreadPoolExecutor(8) as pool:
        failed=[k for k in pool.map(ensure,lookup.values()) if k]
    print("objects",len(lookup),"failed",len(failed))
    if failed:
        raise ValueError(failed)


if __name__=="__main__":
    for base in (exp203.BASE,exp218.BASE):
        recover(exp203.selected(base),exp203.sources(base))
    more=[exp227.BASE/"pair.jsonl",exp229.BASE/"hmi.jsonl",exp232.BASE/"supplement.jsonl"]
    recover([r for p in more for r in read_rows(p)],Path(os.environ["PLC_PATCH"]))
