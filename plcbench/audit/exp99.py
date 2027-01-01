"""Deterministic, metadata-only public ST intake. No file body is consulted."""
from collections import Counter
import re

from ..core.data import ROOT, read, sha
from .common import command, jsonl, read_rows

INTAKE = ROOT / "evidence/99-intake"
EXCLUDE = re.compile(r"(?i)(?:dataset|data[_-]?set|benchmark|agent4plc|plcembed|security|ics_ids|"
                     r"tree-sitter|malware|anomaly|exploit|/AI_DUMP|realplc-agent|corpus|fuzz|compiler|"
                     r"/tests?/|/generated/|/node_modules/)")


def select(hits, seen, *, extensions=(".st", ".tcpou")):
    repos, old = set(seen["repos"]), set(seen["blobs"])
    ids, per = set(), Counter()
    for hit in sorted(hits, key=lambda h: (h["repo"].lower(), h["path"], h["blob"])):
        repo, blob, path = hit["repo"], hit["blob"], hit["path"]
        key = repo.lower()
        ref = re.search(r"/blob/([a-f0-9]{40})/", hit["link"])
        if (not ref or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[a-f0-9]{40}", blob)
                or not path.lower().endswith(extensions) or ".." in path.split("/")):
            reason = "unsupported_metadata"
        elif hit["fork"]:
            reason = "fork"
        elif sha(key.encode()) in repos or blob in old:
            reason = "prior"
        elif EXCLUDE.search(repo + "/" + path):
            reason = "outside_scope"
        elif blob in ids:
            reason = "duplicate_blob"
        elif per[key] >= 3:
            reason = "cap"
        else:
            reason = "kept"
            ids.add(blob)
            per[key] += 1
        yield dict(hit, commit=ref[1] if ref else None, reason=reason)


def run(out):
    pages = read_rows(INTAKE / "index.jsonl.gz")
    hits = [r for p in pages for r in p["items"]]
    rows = list(select(hits, read(INTAKE / "seen.json")))
    keep = [r for r in rows if r["reason"] == "kept"]
    jsonl(out / "selected.jsonl.gz", keep)
    jsonl(out / "excluded.jsonl.gz", (r for r in rows if r["reason"] != "kept"))
    return dict(pages=len(pages), incomplete=sum(p["incomplete"] for p in pages), hits=len(hits),
                reasons=dict(Counter(r["reason"] for r in rows)),
                repos=len({r["repo"].lower() for r in keep}), owners=len({r["repo"].split("/")[0].lower() for r in keep}))


if __name__ == "__main__":
    command(run, __doc__)
