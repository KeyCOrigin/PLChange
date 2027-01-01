"""Exp84c. Can a low or high simultaneous reset safely truncate counter history?"""
from collections import Counter
from functools import lru_cache

from ..core.data import ROOT
from .blocks import Block
from .common import archive, command, grouped, jsonl, read_rows
from .exp84a import GRID, reachable

METHODS = ("cold", "bit", "extra_scan")


def replay(block, prefix, mode):
    """All prefixes start at a known cold boundary. No inferred bits from missing data."""
    if block.name not in ("CTU", "CTD") or block.outer != 1:
        raise ValueError("Requires outer=1")
    if not prefix or mode not in ("full", *METHODS):
        raise ValueError("Expected a nonempty prefix and known mode")
    start = 0
    state = block.initial
    if mode != "full":
        start = next((i for i in range(len(prefix) - 1, -1, -1) if prefix[i] >= 2), 0)
        if start and prefix[start] == 3:
            if mode == "bit":
                state = (0, 0, prefix[start - 1] & 1)
            if mode == "extra_scan":
                start -= 1
    for x in prefix[start:]:
        state, q = block.step(state, x)
    return state, q, len(prefix) - start


@lru_cache(maxsize=32768)
def earliest(block, state):
    return len(block.witness(state, block.migrate(state, "drop_outer")))


def case(block, prefix, key, check_next=False):
    state, q, n = replay(block, prefix, "full")
    delay = earliest(block, state)
    result = dict(key=key, block=block.name, pv=block.pv, prefix=prefix, state=state, q=q, earliest=delay,
                  length=n, reset=next((str(x) for x in reversed(prefix) if x >= 2), "none"), methods={})
    for mode in METHODS:
        actual, output, scans = replay(block, prefix, mode)
        depth = earliest(block, actual)
        result["methods"][mode] = dict(state=actual, q=output, earliest=depth, scans=scans)
        if check_next:
            result["methods"][mode]["divergent_inputs"] = [
                v for v in block.alphabet if block.step(state, v) != block.step(actual, v)]
    return result


def outcomes(item, mode):
    actual = item["methods"][mode]
    return dict(state_mismatch=int(item["state"] != actual["state"]),
                q_mismatch=int(item["q"] != actual["q"]),
                false_negative=int(item["earliest"] > 0 and not actual["earliest"]),
                false_positive=int(not item["earliest"] and actual["earliest"] > 0),
                earliest_mismatch=int(item["earliest"] != actual["earliest"]),
                next_mismatch=len(actual.get("divergent_inputs", [])), scans=actual["scans"])


def summarize(rows):
    result = dict(n=len(rows), full_scans=sum(r["length"] for r in rows),
                  risk=sum(bool(r["earliest"]) for r in rows))
    for mode in METHODS:
        counts = Counter()
        for r in rows:
            counts.update(outcomes(r, mode))
        result[mode] = dict(counts)
    return result


def boundaries():
    for name in ("CTU", "CTD"):
        for pv in GRID:
            block = Block(name, pv=pv, outer=1)
            for state, prefix in reachable(block):
                for signal in (2, 3):
                    key = [name, pv, state, signal]
                    yield case(block, prefix + (signal,), key, check_next=True)


def run(out):
    public = [x for x in archive("data/micro") if x["policy"] == "drop_outer"]
    synthetic = read_rows(ROOT / "evidence/84b-order/inputs.jsonl.gz")
    summary = {}
    failures = []
    for group, source, n in [("public", public, 774), ("order", synthetic, 1536),
                             ("transitions", None, 18072)]:
        rows = list(boundaries()) if source is None else [
            case(Block.from_row(r), r["prefix"], r["id"]) for r in source]
        if len(rows) != n:
            raise ValueError("Unexpected sample count")
        jsonl(out / (group + ".jsonl.gz"), rows)
        summary[group] = dict(overall=summarize(rows),
                              by_reset={k: summarize(v) for k, v in grouped(rows, lambda x: x["reset"]).items()})
        for row in rows:
            for mode in METHODS:
                errors = [k for k, value in outcomes(row, mode).items() if value and k != "scans"]
                if errors:
                    failures.append(dict(group=group, key=row["key"], method=mode, errors=errors))
    jsonl(out / "failures.jsonl.gz", failures)
    if any(row["method"] != "cold" for row in failures):
        raise ValueError("Restoration failed. Review the saved cases.")
    return summary


if __name__ == "__main__":
    command(run, __doc__)
