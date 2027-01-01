"""Freeze the second unseen intake from metadata only; exclude all earlier hits."""
from collections import Counter

from ..core.data import ROOT, read, sha
from .common import command, jsonl, read_rows
from .exp99 import INTAKE, select

BASE = ROOT/"evidence/111-intake"


def exclusions():
    old = read(INTAKE/"seen.json")
    hits = [r for page in read_rows(INTAKE/"index.jsonl.gz") for r in page["items"]]
    return dict(repos=sorted(set(old["repos"]) | {sha(r["repo"].lower().encode()) for r in hits}),
                blobs=sorted(set(old["blobs"]) | {r["blob"] for r in hits}))


def selection():
    return read_rows(BASE/"plan/selected.jsonl.gz")


def run(out):
    pages = read_rows(BASE/"index.jsonl.gz")
    if len({(p["query"], p["page"]) for p in pages}) != len(pages):
        raise ValueError("Duplicate search page")
    seen = exclusions()
    hits = [r for p in pages for r in p["items"]]
    records = list(select(hits, seen))
    kept = [r for r in records if r["reason"] == "kept"]
    if any(sha(r["repo"].lower().encode()) in seen["repos"] or r["blob"] in seen["blobs"] for r in kept):
        raise ValueError("Overlap with prior intake")
    jsonl(out/"selected.jsonl.gz", kept)
    jsonl(out/"excluded.jsonl.gz", (r for r in records if r["reason"] != "kept"))
    return dict(pages=len(pages), missing=24-len(pages), incomplete=sum(p["incomplete"] for p in pages),
                excluded_registry={k: len(v) for k, v in seen.items()}, hits=len(hits),
                reasons=dict(Counter(r["reason"] for r in records)),
                repos=len({r["repo"].lower() for r in kept}), owners=len({r["repo"].lower().split("/")[0] for r in kept}))


if __name__ == "__main__":
    command(run, __doc__)
