"""Reconstruct the pre-inference inputs, prompts and assignments."""
from ..audit.common import command, jsonl
from .cases import SEED, SYSTEM, cases, prompts
from .local import MODELS


def freeze(out, rows, texts, index, system=SYSTEM, **metadata):
    jsonl(out / "cases.jsonl.gz", rows)
    jsonl(out / "prompts.jsonl.gz", texts)
    jsonl(out / "assignments.jsonl.gz", index)
    return dict(system=system, models=MODELS, cases=len(rows), assignments=len(index),
                prompts=len(texts), **metadata)


def run(out):
    items = cases()
    return freeze(out, items, *prompts(items), seed=SEED)


if __name__ == "__main__":
    command(run, __doc__)
