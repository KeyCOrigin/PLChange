"""Scan every project for pin writes and mirrored timer anomalies. Isolate unreset experiments."""
from collections import Counter
import sys
from ..core.data import ROOT
from ..networks.pins import inspect
from ..networks.trials import actions
from .common import command,jsonl,read_rows
from .exp97 import check_native
from . import dual,exp203

BASE=ROOT/"evidence/209-pins"


def scan(out,source):
    rows=[dict(repo=repo,**t) for repo,fs,_ in exp203.projects(source) for t in inspect(fs)]
    jsonl(out/"screen.jsonl.gz",rows)
    jsonl(out/"candidates.jsonl",(r for r in rows if r["status"]=="paired_pt"))
    return dict(status=Counter(r["status"] for r in rows),cones=Counter(r["cohort"] for r in rows if "model" in r))


def grid(base):
    check_native(base/"source")
    for i,r in enumerate(read_rows(base/"source/screen.jsonl.gz")):
        if r["status"]=="eligible":
            for j in actions(r["model"]):
                yield dict(repo=r["repo"],index=i,unit=r["unit"],job=j,model=r["model"])


def score(out,rows):
    return dict(slices=len({r["index"] for r in rows}),
                active=len({r["index"] for r in rows if any(v&15 for v in r["python"])}))


def main(base,source):
    if "--source" in sys.argv:
        sys.argv.remove("--source")
        command(lambda out:scan(out,source),__doc__)
    else:
        dual.main(base,lambda:grid(base),score)


if __name__=="__main__":
    main(BASE,exp203.BASE)
