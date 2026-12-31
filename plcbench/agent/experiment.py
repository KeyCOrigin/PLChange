"""Bounded action selection and re-execution of recorded policy choices."""
import math

from ..core.data import dump, sha
from .model import ASSETS, MODEL, REV, WEIGHTS, LocalModel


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
