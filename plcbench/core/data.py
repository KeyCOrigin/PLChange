"""Access the pinned v1 task inputs without loading the gold records."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "PLChange-Exp5D.zip"
ARCHIVE_SHA = "e3a3bb3ce03fca1bce31cb182fa06d23d8d5a994a3e2b04496901c33dc872fd1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def t2_inputs():
    """Return ID, split and program contents. Keep provenance out of the policy input."""
    if sha(ARCHIVE.read_bytes()) != ARCHIVE_SHA:
        raise ValueError("Unknown archive")
    with ZipFile(ARCHIVE) as z:
        lines = z.read("PLChange-Bench-v1/data/T2.jsonl").splitlines()
    return {t["id"]: (t["split"], {k: t[k] for k in ("I", "O", "old", "new")})
            for t in map(json.loads, lines)}
