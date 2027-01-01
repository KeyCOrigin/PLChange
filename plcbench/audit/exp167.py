"""Re-establish the original straight-line intake on the two now historical cohorts."""
from collections import Counter
from pathlib import Path
import os
import re

from ..core.data import ROOT
from ..networks.callgraph import Project,FB,VARS
from ..networks.intake import git_id
from ..networks.linkage import scan
from .common import command,grouped,jsonl,read_rows
from .exp97 import check_native
from .exp139 import selection
from .exp150 import selection as supplement

BASE=ROOT/"evidence/167-baseline"


def files(rows,cache):
    result={}
    for s in rows:
        p=cache/s["blob"]
        if p.is_file():
            raw=p.read_bytes()
            if git_id(raw)!=s["blob"]:
                raise ValueError("Source hash mismatch")
            result[s["path"]]=raw
    return result


def old():
    cache=Path(os.environ["PLC_PROJECTS"])
    for group,index in (("146",selection()),("151",supplement())):
        for repo,rows in grouped(index,lambda x:x["repo"]).items():
            fs=files(rows,cache)
            if len(fs)!=len(rows):
                raise ValueError("Incomplete previous cache")
            yield group,repo,fs


def baseline(out):
    rows=[]
    for batch,repo,fs in old():
        p=Project(fs)
        r=scan(p)
        units=[]
        for u in p.all():
            sites=[c for c in u.calls if c["type"] in FB]
            if not any(c["type"] in ("ton","tof") for c in sites):
                continue
            s=VARS.sub("",u.src)
            instances={c["instance"] for c in sites}
            units.append(dict(file=u.file,unit=u.name,calls=len(sites),blocks=len(instances),
                              case=bool(re.search(r"\bcase\b",s)),repeated=len(sites)>len(instances),
                              conditional=bool(re.search(r"\b(?:case|if)\b",s))))
        rows.append(dict(batch=batch,repo=repo,files=len(fs),units=units,slices=len(r["slices"]),
                         routes=len(r["timers"]),rejected=r["exclusions"]))
    jsonl(out/"baseline.jsonl.gz",rows)
    return dict(files=sum(r["files"] for r in rows),repos=len(rows),routes=sum(r["routes"] for r in rows),
                slices=sum(r["slices"] for r in rows))


def run(out):
    check_native(BASE/"source")
    rows=read_rows(BASE/"source/baseline.jsonl.gz")
    groups={}
    for g,cohort in grouped(rows,lambda t:t["batch"]).items():
        prev=ROOT/("evidence/146-projects" if g=="146" else "evidence/151-coverage")
        check_native(prev/"extraction")
        ref={r["repo"]:r for r in read_rows(prev/"extraction/projects.jsonl.gz")}
        for r in cohort:
            t=ref.pop(r["repo"])
            if (r["slices"],r["routes"],r["rejected"])!=(len(t["slices"]),len(t["timers"]),t["exclusions"]):
                raise ValueError("Control drift")
        if ref:
            raise ValueError("Incomplete comparison")
        groups[g]=dict(repos=len(cohort),timed=sum(bool(r["units"]) for r in cohort),
                       multi=sum(any(u["blocks"]>=2 for u in r["units"]) for r in cohort),
                       **{key:sum(any(u[key] for u in r["units"]) for r in cohort)
                          for key in ("case","repeated","conditional")})
    jsonl(out/"no_slices.jsonl.gz",(r for r in rows if not r["slices"]))
    return groups


if __name__=="__main__":
    import sys
    source="--source" in sys.argv
    if source:
        sys.argv.remove("--source")
    command(baseline if source else run,__doc__)
