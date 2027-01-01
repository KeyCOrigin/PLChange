"""Fetch only immutable public source blobs; record all failures without retrying the selection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
from pathlib import Path
import subprocess
from urllib.parse import quote

from ..audit.common import command, jsonl, read_rows
from ..audit.exp99 import INTAKE
from ..core.data import ROOT, sha
from .extract import extract

BENCH = ROOT / "evidence/100-networks"


def fetch(row, dest):
    blob = row["blob"]
    file = dest / blob
    if file.is_file():
        return True
    url = "https://raw.githubusercontent.com/" + row["repo"] + "/" + row["commit"] + "/" + quote(row["path"])
    for cmd in (["curl", "--silent", "--fail", "--max-time", "22", "--max-filesize", "2000000", url],
                ["gh", "api", "-H", "Accept: application/vnd.github.raw+json",
                 f"repos/{row['repo']}/git/blobs/{blob}"]):
        try:
            raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, timeout=28)
        except (subprocess.SubprocessError, OSError):
            continue
        if len(raw) <= 2_000_000 and git_id(raw) == blob:
            file.write_bytes(raw)
            return True
    return False


def git_id(raw):
    return sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()


def select():
    return read_rows(INTAKE / "plan/selected.jsonl.gz")


def evaluate(source, row):
    path = source / row["blob"]
    if not path.is_file():
        return dict(blob=row["blob"], status="missing", matches=[])
    raw = path.read_bytes()
    if git_id(raw) != row["blob"]:
        raise ValueError("Source hash changed")
    matches, log = extract(raw, row["path"].lower().split(".")[-1])
    return dict(blob=row["blob"], status="extracted" if matches else "unsupported",
                sha256=sha(raw), stats=log, matches=matches)


def inventory(source, out):
    rows = [evaluate(source, row) for row in select()]
    jsonl(out / "inventory.jsonl.gz", rows)
    return dict(files=len(rows), available=sum(r["status"] != "missing" for r in rows),
                extracted=sum(bool(r["matches"]) for r in rows))


if __name__ == "__main__":
    import sys
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--download", action="store_true")
    opts, extra = p.parse_known_args()
    if opts.download:
        opts.cache.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(5) as pool:
            fetched = list(pool.map(lambda r: fetch(r, opts.cache), select()))
        print("Retrieved", sum(fetched), "of", len(fetched), flush=True)
    sys.argv[1:] = extra
    command(lambda out: inventory(opts.cache, out), __doc__)
