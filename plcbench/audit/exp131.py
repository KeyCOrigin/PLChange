"""Fourth intake. Keep broad text-format searches limited to PLC-labelled metadata."""
from collections import Counter
import re

from ..core.data import ROOT,sha
from .common import command,jsonl,read_rows
from .exp99 import INTAKE,select
from .exp111 import BASE as SECOND
from .exp122 import BASE as THIRD,split

BASE = ROOT/"evidence/131-intake"
DOMAIN = re.compile(r"plc|codesys|twincat|iec.?61131|ladder|structured.?text|tia.?portal|"
                    r"automat(?:ion|iz)|siemens|schneider|beckhoff|s7[-_ ]?1[25]00|"
                    r"rslogix|factory.?io|beremiz|co.?de.?sys|tia[-_]|wago|osc[aA]t|"
                    r"\b(?:ton|tof|iecst|iec|fbd)\b",re.I)
SKIP = re.compile(r"(?i)(?:lockfile|/build/|/firmware/|/bin/|/dist/|manifest\.xml|requirements\.txt)")


def selection():
    return read_rows(BASE/"plan/selected.jsonl.gz")


def run(out):
    pages = read_rows(BASE/"index.jsonl.gz")
    if len({(p["query"],p["page"]) for p in pages})!=len(pages):
        raise ValueError("Repeated page")
    _,reg,_ = split()
    seen = [r for source in (INTAKE,SECOND,THIRD)
            for p in read_rows(source/"index.jsonl.gz") for r in p["items"]]
    reg["repos"].update(sha(r["repo"].lower().encode()) for r in seen)
    reg["blobs"].update(r["blob"] for r in seen)
    owners = {r["repo"].lower().split("/")[0] for r in seen}
    pool,excluded,kept = [],[],[]
    for p in pages:
        for r in p["items"]:
            ext = r["path"].lower().split(".")[-1]
            path = r["repo"]+"/"+r["path"]
            if SKIP.search(path) or (ext in ("txt","xml","exp","scl") and not DOMAIN.search(path)):
                excluded.append(dict(r,reason="non_domain"))
                continue
            pool.append(r)
    for r in select(pool,reg,extensions=(".st",".tcpou",".exp",".scl",".iecst",".xml",".txt")):
        if r["reason"]=="kept":
            if r["blob"] in reg["blobs"] or sha(r["repo"].lower().encode()) in reg["repos"]:
                raise ValueError("History overlap")
            kept.append(dict(r,prior_owner=r["repo"].split("/")[0].lower() in owners))
        else:
            excluded.append(r)
    jsonl(out/"selected.jsonl.gz",kept)
    jsonl(out/"excluded.jsonl.gz",excluded)
    return dict(pages=len(pages),missing=40-len(pages),incomplete=sum(p["incomplete"] for p in pages),
                hits=len(kept)+len(excluded),excluded=dict(Counter(r["reason"] for r in excluded)),
                kept=len(kept),repos=len({r["repo"].lower() for r in kept}),
                owners=len({r["repo"].split("/")[0].lower() for r in kept}),
                prior_owner=sum(r["prior_owner"] for r in kept),
                formats=dict(Counter(r["path"].lower().split(".")[-1] for r in kept)))


if __name__=="__main__":
    command(run,__doc__)
