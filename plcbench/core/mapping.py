"""Shared syntax and simultaneous evaluation of one-shot state assignments."""
from itertools import combinations
import re

from . import parse


def pins(job):
    names = [parse(job[k], job["I"], job["O"])[1] for k in ("old", "new")]
    if names[0] - names[1]:
        raise ValueError("A rejected update cannot be repaired by a state mapping")
    return sorted(names[0]), sorted(names[1] - set(job["O"]))


def expressions(names, grammar):
    if grammar not in ("literal", "boolean"):
        raise ValueError("Unknown grammar")
    yield from ("0", "1")
    yield from names
    for x in names:
        yield "!" + x
    if grammar == "boolean":
        for op in "&|^":
            for x, y in combinations(names, 2):
                yield x + op + y


def evaluate(expr, state):
    if expr in ("0", "1"):
        return expr == "1"
    if len(expr) == 1 and expr.isupper():
        return expr in state
    if re.fullmatch("![A-Z]", expr):
        return expr[1] not in state
    if re.fullmatch("[A-Z][&|^][A-Z]", expr):
        x, y = expr[0] in state, expr[2] in state
        return {"&": x and y, "|": x or y, "^": x != y}[expr[1]]
    raise ValueError("Unsupported expression")


def validate(job, mapping, grammar="boolean"):
    names, targets = pins(job)
    allowed = set(expressions(names, grammar))
    if not isinstance(mapping, dict) or any(
        k not in targets or not isinstance(expr, str) or expr not in allowed
        for k, expr in mapping.items()
    ):
        raise ValueError("Only known local targets and old state expressions are allowed")


def migrate(state, mapping):
    # Every RHS reads the original snapshot, never a previous assignment.
    return frozenset((state - mapping.keys()) | {k for k, e in mapping.items() if evaluate(e, state)})
