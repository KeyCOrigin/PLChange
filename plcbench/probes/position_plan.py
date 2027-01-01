"""Regression on final-bit interference. No PLC risk label is used in this subtask."""
from ..audit.common import command, read_rows
from ..core.data import ROOT, dump
from .cases import uid
from .freeze import freeze
from .intervene import BASE
from .local import BIT_SYSTEM

POSITION = ROOT / "evidence/88b-position"


def text(bits, mode):
    if mode == "X":
        return f"Bit sequence: {dump(bits)}. What is the SECOND TO LAST bit?"
    if mode in ("last", "trim"):
        source = bits if mode == "last" else bits[:-1]
        return f"Bit sequence: {dump(source)}. What is the LAST bit?"
    if mode == "mark":
        seq = ",".join(map(str, bits[:-2])) + f",<{bits[-2]}>,{bits[-1]}"
        return f"Bit sequence: [{seq}]. What is the bit marked with angle brackets?"
    raise ValueError(mode)


def cases():
    rows = read_rows(BASE / "plan/cases.jsonl.gz")
    result = []
    for r in rows:
        if r["delayed"] or r["x"] >= 2:
            continue
        for end in (0, 1):
            bits = [u & 1 for u in r["prefix"][:-1]] + [end]
            result.append(dict(id=uid([r["group"], bits]), group=r["group"], n=r["n"], bits=bits))
    return result


def prepare(out):
    data = cases()
    texts, assignments = {}, []
    for row in data:
        for v in ("X", "last", "trim", "mark"):
            prompt = text(row["bits"], v)
            key = uid(prompt)
            if texts.setdefault(key, prompt) != prompt:
                raise ValueError("Prompt collision")
            assignments.append(dict(id=row["id"], view=v, prompt=key))
    return freeze(out, data, [dict(key=k, text=v) for k, v in sorted(texts.items())], assignments,
                  system=BIT_SYSTEM)


if __name__ == "__main__":
    command(prepare, __doc__)
