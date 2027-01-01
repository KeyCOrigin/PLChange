"""Freeze source constraints and separate old-registry from third-batch extractions."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from ..core.data import ROOT, sha
from ..networks.intake import fetch, git_id
from ..networks.study import expand, SEEN, HOLDOUT
from ..networks.chains import signature
from ..networks.export import extract
from ..networks.reachable import resolve
from .common import command,jsonl,read_rows
from .exp97 import check_native
from .exp122 import selection
from .exp131 import selection as fourth_selection
from .exp123 import BLOB

OLD = ROOT/"evidence/124-context"
NEW = ROOT/"evidence/126-intake"


def inventory(old, recent, unseen, fourth):
    if unseen:
        for r in (fourth_selection() if fourth else selection()):
            yield ("fourth" if fourth else "blind"),unseen,r,None
    else:
        for name,source,cache in (("first",SEEN,old),("second",HOLDOUT,recent)):
            for r in expand(source)[0]:
                yield name,cache,r,r["matches"]


def scan(out,old=None,recent=None,unseen=None,fourth=False):
    data, matches = [], []
    shapes = {r["topology"] for source in (SEEN,HOLDOUT) for r in expand(source)[1].values()}
    if fourth:
        shapes.update(sample["topology"] for sample in samples(True))
    for batch,cache,r,expected in inventory(old,recent,unseen,fourth):
        row = dict(batch=batch,repo=r["repo"],blob=r["blob"],link=r["link"],
                   prior_owner=r.get("prior_owner"),status="missing",keys=[])
        data.append(row)
        f = cache/r["blob"]
        if not f.is_file():
            if expected is not None:
                raise ValueError("Old file missing")
            continue
        raw = f.read_bytes()
        if git_id(raw)!=r["blob"]:
            raise ValueError("Source mismatch")
        ms,log = extract(raw,r.get("path",r["link"]).split(".")[-1].lower())
        if expected is not None and [{k:v for k,v in m.items() if k!="context"} for m in ms]!=expected:
            raise ValueError("Old extraction changed")
        row.update(digest=sha(raw),status="parsed" if ms else "unsupported",stats=log,
                   keys=[m["key"] for m in ms])
        for m in ms:
            g = m["context"]
            if m["key"].startswith("209126") and r["blob"]==BLOB and g["times"]!={"p0":1000}:
                raise ValueError("Missing source preset")
            resolved = resolve(m["net"],g)
            matches.append(dict(m,repo=r["repo"],blob=r["blob"],batch=batch,prior_owner=r.get("prior_owner"),
                                novel=m["topology"] not in shapes,source_key=signature(resolved)))
    jsonl(out/"files.jsonl.gz",data)
    jsonl(out/"templates.jsonl.gz",matches)
    jsonl(out/"not_parsed.jsonl.gz",(r for r in data if not r["keys"]))
    return dict(files=len(data),status=dict(Counter(r["status"] for r in data)),matches=len(matches),
                repos=len({r["repo"] for r in matches}),templates=len({r["key"] for r in matches}),
                novel_shapes=len({r["topology"] for r in matches if r["novel"]}),
                symbolic=len({r["key"] for r in matches if r["symbolic"]}),
                bound=sum(bool(r["context"]["times"]) for r in matches),
                triple=len({r["key"] for r in matches if r["width"]==3}),
                inputs=dict(Counter(p["kind"] for r in matches for p in r["context"]["ports"])))


def samples(blind):
    base = ROOT/"evidence/132-fourth" if blind=="fourth" else (NEW if blind else OLD)
    check_native(base/"extraction")
    return read_rows(base/"extraction/templates.jsonl.gz")


if __name__ == "__main__":
    p = argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    for name in ("old","recent","unseen"):
        p.add_argument("--"+name,type=Path)
    p.add_argument("--fourth",action="store_true")
    p.add_argument("--download",action="store_true")
    a,sys.argv[1:] = p.parse_known_args()
    if a.download:
        if not a.unseen:
            raise ValueError("Download only to new intake")
        a.unseen.mkdir(parents=True,exist_ok=True)
        with ThreadPoolExecutor(5) as pool:
            hits = list(pool.map(lambda r:fetch(r,a.unseen),fourth_selection() if a.fourth else selection()))
        print("Retrieved",sum(hits),"of",len(hits),flush=True)
    command(lambda out:scan(out,a.old,a.recent,a.unseen,a.fourth),__doc__)
