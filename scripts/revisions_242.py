"""Validate parent and paths in a local mirror and archive content by Git blob id outside Git."""
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from history_240 import git
from plcbench.audit import exp240,exp241
from plcbench.audit.common import read_rows
from plcbench.networks.intake import git_id


def retrieve(r):
    repo=Path(os.environ["PLC239_REPOS"])/r["repo"].replace("/","--")
    cache=Path(os.environ["PLC239_PAIRS"])
    cache.mkdir(exist_ok=True,parents=True)
    try:
        assert git(repo,"show","-s","--format=%P",r["commit"]).decode().strip()==r["parent"]
        for key,version in (("before","parent"),("after","commit")):
            assert git(repo,"rev-parse",r[version]+":"+r["path"]).decode().strip()==r[key]
            data=git(repo,"cat-file","blob",r[key])
            if git_id(data)!=r[key]:
                raise ValueError("corrupt blob")
            (cache/r[key]).write_bytes(data)
        return True
    except Exception as ex:
        print(r["commit"],type(ex).__name__)
        return False


if __name__=="__main__":
    exp241.verify()
    with ThreadPoolExecutor(6) as pool:
        print("verified",sum(pool.map(retrieve,read_rows(exp240.BASE/"result/candidates.jsonl"))))
