"""Common input, policy and recording primitives for the interactive experiments."""
import json
import math
import platform
from pathlib import Path

from .logic import equal
from .model import ASSETS, MODEL, REV, WEIGHTS, LocalModel
from .workspace import archived, dump, load, manifest, read, sha, write

# Known synthetic regressions already reviewed in the upstream baseline. Never blind test data.
DELAY = ("a69538bff6ba13a2", "bf6a1dec5bb73565", "6b0763db6df85c41",
         "477f11210770faac", "2b1b9a723b0d35a5")
# Original Boolean unit fixtures. No answer or reference trace is provided to either policy.
FIXTURES = {
    "two-tick-history": dict(I="A", O="X", old="X Y;Y AZ;Z A", new="X M;M AZ;Z A;Y AZ"),
    "two-buffers": dict(I="ABC", O="XY",
                        old="X P;Y Q;P MR;Q NR;M A;N B;R C",
                        new="X P;Y Q;P M;Q N;M AC;N BC;R C"),
    "parity-cache": dict(I="AB", O="X", old="X Mn mN;M A;N B", new="X P;P Ab aB;M A;N B"),
}


def cases(package=None):
    if package:
        task = load(package)
        return {task["source"]["id"]: ("package", task["version"], task["job"])}
    result = {}
    for key, files in archived().items():
        split = json.loads(files["source.json"])["split"]
        if split == "dev" or key in DELAY:
            t = manifest(files)
            result[key] = ("dev" if split == "dev" else "regression", t["version"], t["job"])
    for key, job in FIXTURES.items():
        result[key] = ("fixture", sha(dump(job).encode()), job)
    return result


def policy(folder):
    if not folder:
        return None, {"kind": "first"}
    model = LocalModel(folder, "interactive")
    return model, model.config


class Decisions:
    """Keep the policy unaware of task IDs, labels, source groups and verifier state."""

    def __init__(self, config, model=None, recorded=None):
        self.kind = config["kind"]
        self.model = model
        self.recorded = recorded
        self.items = []
        if self.kind == "model":
            for k, v in (("name", MODEL), ("weights", WEIGHTS), ("revision", REV), ("assets", ASSETS)):
                if config.get(k) != v:
                    raise ValueError("Unexpected model metadata")
            if model is None and recorded is None:
                raise ValueError("Missing local model")
        elif config != {"kind": "first"}:
            raise ValueError("Unknown decision policy")

    def choose(self, prompt, labels):
        if not labels or len(labels) != len(set(labels)):
            raise ValueError("Invalid action set")
        record = {"prompt": sha(prompt.encode()), "choices": labels}
        if self.kind == "model" and len(labels) > 1:
            if self.recorded is not None:
                if len(self.items) >= len(self.recorded):
                    raise ValueError("Truncated decision log")
                saved = self.recorded[len(self.items)]
                logits, tokens = saved["logits"], saved["input_tokens"]
            else:
                logits, tokens = self.model.rank(prompt, labels)
            if (set(logits) != set(labels) or type(tokens) is not int or tokens <= 0 or
                    any(type(x) not in (int, float) or not math.isfinite(x) for x in logits.values())):
                raise ValueError("Invalid decision data")
            pick = max(labels, key=logits.get)
            record.update(logits=logits, input_tokens=tokens)
        else:
            pick = labels[0]
        record["pick"] = pick
        self.items.append(record)
        return pick


def validate_budget(n):
    if type(n) is not int or not 1 <= n <= 64:
        raise ValueError("Budget must be 1..64")


def fingerprint(record):
    return sha(dump(record).encode())


def save(folder, config, rows, summarize):
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "config.json", {**config, "python": platform.python_version()})
    with (folder / "episodes.jsonl").open("x", encoding="utf-8") as stream:
        for row in rows:
            print(dump(row), file=stream, flush=True)
    data = read_rows(folder)
    summary = summarize(data)
    write(folder / "summary.json", summary)
    write(folder / "hashes.json", checksums(folder))
    return summary


def read_rows(folder):
    return list(map(json.loads, (folder / "episodes.jsonl").read_text(encoding="utf-8").splitlines()))


def checksums(folder):
    return {k: sha((folder / k).read_bytes()) for k in ("config.json", "episodes.jsonl", "summary.json")}


def verify(folder, config, rows, summarize):
    if not equal(read(folder / "hashes.json"), checksums(folder)):
        raise ValueError("Files changed")
    original = read(folder / "config.json")
    if not original.pop("python", None) or not equal(original, config):
        raise ValueError("Configuration mismatch")
    saved = read_rows(folder)
    for old, new in zip(saved, rows, strict=True):
        if not equal(old, new):
            raise ValueError(f"Episode mismatch for {new['id']}")
    summary = summarize(saved)
    if not equal(summary, read(folder / "summary.json")):
        raise ValueError("Summary mismatch")
    return summary
