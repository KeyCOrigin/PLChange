"""One-time pre-screen against earlier local PLChange inventories. Store opaque identifiers only."""
from hashlib import sha256, sha1
import json
from pathlib import Path
import re
import subprocess
import sys

root = Path(".plchange-evidence")
repos, blobs = set(), set()
NAME = r"[\w.-]+/[\w.-]+"


def remember(name):
    key = name.lower().removesuffix(".git")
    if re.fullmatch(NAME, key):
        repos.add(sha256(key.encode()).hexdigest())


def scan(text):
    for name in re.findall(r"(?:github\.com[/:]|api\.github\.com/repos/|raw\.githubusercontent\.com/|"
                           r'"(?:repo|repository|full_name|nameWithOwner)"\s*:\s*")(' + NAME + ")", text):
        remember(name)
    for blob in re.findall(r"[a-f0-9]{40}\b", text):
        blobs.add(blob)


for d in ("11-sources", "or30", "e38", "e50", "e61", "e73", "public-data"):
    folder = root / d
    for p in folder.iterdir():
        if p.is_file() and p.suffix in (".json", ".tsv", ".csv", ".log", ".py", ".md", ".list", ""):
            if p.stat().st_size > 20000000:
                continue
            text = p.read_text(errors="replace")
            scan(text)
            if p.suffix in ("", ".tsv"):
                for line in text.splitlines():
                    remember(line.split("\t")[0].strip())
            if p.name in ("altrepos.json", "xmlrepos.json"):
                for rec in json.loads(text):
                    remember(rec[0])
    for p in folder.glob("repos/*"):
        remember(p.name.replace("--", "/", 1))
    for sub in ("src", "repos", "raw", "index", "meta", "graph"):
        for p in (folder/sub).rglob("*"):
            if not p.is_file() or p.is_symlink() or p.stat().st_size > 10000000:
                continue
            if p.suffix.lower() in (".st", ".tcpou", ".stx", ".scl", ".xml", ".plcopen"):
                raw = p.read_bytes()
                blobs.add(sha1(b"blob %d\0" % len(raw)+raw, usedforsecurity=False).hexdigest())
            if p.suffix in (".json", ".csv") or p.name == "config":
                scan(p.read_text(errors="replace"))
    for config in folder.glob("*/.git/config"):
        scan(config.read_text(errors="replace"))
pattern = r'github\.com/|"repo"|"repository"|"blob"|"full_name"'
for rev in ("24f24e1", "73f13eb", "a60012d"):
    out = subprocess.run(["git", "grep", "-hIE", pattern, rev, "--", "fixtures", "docs", "evidence",
                          "scripts", "plcbench"], capture_output=True, check=True)
    scan(out.stdout.decode(errors="replace"))
Path(sys.argv[1]).write_text(json.dumps({"repos": sorted(repos), "blobs": sorted(blobs)},separators=(",",":"))+"\n")
print("Excluded repository keys and historical object ids", len(repos), len(blobs))
