"""Apply shared declarations and writer checks across all development projects."""
from collections import Counter
import sys
from ..networks.site import extract
from ..core.data import ROOT
from .common import command,jsonl,read_rows
from . import exp169,exp203
from .exp97 import check_native

BASE=ROOT/"evidence/205-shared"


def collect(out,source=exp203.BASE,prior=()):
    check_native(source/"result")
    rows=[]
    duplicates=[]
    for repo,fs,missing in exp203.projects(source):
        r=extract(fs)
        for k in ("cases","controls","conditional"):
            duplicates.extend(dict(t,repo=repo) for t in r[k] if t["key"] in prior)
            r[k]=[t for t in r[k] if t["key"] not in prior]
        rows.append(dict(repo=repo,batch=source.name,missing=missing,**r))
    jsonl(out/"inventory.jsonl.gz",rows)
    jsonl(out/"duplicates.jsonl.gz",duplicates)
    return dict(repos=len(rows),duplicates=len(duplicates),
                rejected=Counter(t["status"] for r in rows for t in r["rejected"]),
                **{k:Counter(t["cohort"] for r in rows for t in r[k]) for k in ("cases","controls","conditional")})


def inventory(base=BASE):
    check_native(base/"source")
    return read_rows(base/"source/inventory.jsonl.gz")


def main(base,source,prior=()):
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:collect(out,source,prior),__doc__)
    else:
        command(lambda out:exp169.summarize(out,base,extended=True),__doc__)


if __name__=="__main__":
    main(BASE,exp203.BASE)
