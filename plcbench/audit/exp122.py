"""Third public code index, excluding all prior index hits before reading bodies."""
from collections import Counter
from ..core.data import ROOT, sha
from .common import command, jsonl, read_rows
from .exp99 import select, INTAKE
from .exp111 import exclusions, BASE as PREVIOUS

BASE = ROOT/"evidence/122-intake"


def split():
    pages = read_rows(BASE/"index.jsonl.gz")
    if len(set((p["query"], p["page"]) for p in pages)) != len(pages):
        raise ValueError("Duplicate page")
    old = exclusions()
    previous = [r for source in (INTAKE, PREVIOUS)
                for p in read_rows(source/"index.jsonl.gz") for r in p["items"]]
    reg = dict(repos=set(old["repos"]) | {sha(r["repo"].lower().encode()) for r in previous},
               blobs=set(old["blobs"]) | {r["blob"] for r in previous})
    owners = {r["repo"].lower().split("/")[0] for r in previous}
    records = [dict(r, prior_owner=r["repo"].lower().split("/")[0] in owners)
               for r in select([r for p in pages for r in p["items"]], reg)]
    return pages, reg, records


def selection():
    return read_rows(BASE/"plan/selected.jsonl.gz")


def run(out):
    pages, reg, rows = split()
    kept = [r for r in rows if r["reason"]=="kept"]
    if any(sha(r["repo"].lower().encode()) in reg["repos"] or r["blob"] in reg["blobs"] for r in kept):
        raise ValueError("Overlap")
    jsonl(out/"selected.jsonl.gz", kept)
    jsonl(out/"excluded.jsonl.gz", (r for r in rows if r["reason"]!="kept"))
    return dict(pages=len(pages), missing=40-len(pages), incomplete=sum(p["incomplete"] for p in pages),
                prior={k:len(v) for k,v in reg.items()}, hits=len(rows),
                reasons=dict(Counter(r["reason"] for r in rows)),
                repos=len({r["repo"].lower() for r in kept}),
                prior_owner_files=sum(r["prior_owner"] for r in kept),
                owners=len({r["repo"].lower().split("/")[0] for r in kept}))


if __name__ == "__main__":
    command(run, __doc__)
