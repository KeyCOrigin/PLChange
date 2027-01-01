"""Compare native direct execution, native graph closure, v1 and Python simulation."""
from collections import Counter

from ..core.data import dump, read
from ..native.bridge import REV, sources
from ..native.capture import continuation
from ..native.graph import BASE, config, first, load_graphs
from .blocks import Block
from .common import archive, command, digest, grouped, jsonl, read_rows


def emitted(b, s, word):
    q = []
    for u in word:
        s, bit = b.step(s, u)
        q.append(str(bit))
    return s, "".join(q)


def compare(row, native, graph, gold):
    b, cut = Block.from_row(row), row["policy"]
    suffix = continuation(row, gold)
    if tuple(native["suffix"]) != suffix:
        raise ValueError("Changed probe")
    g = graph.trace(row["prefix"], cut, suffix)
    witness = graph.witness(g["before"], g["after"])
    if witness:
        actual = graph.trace(row["prefix"], cut, witness)
        if first(actual["left"], actual["right"]) != len(witness):
            raise ValueError("Native graph witness cannot be replayed")
    state, q = emitted(b, b.initial, row["prefix"])
    alt = b.migrate(state, cut)
    python = dict(q=q, left=emitted(b, state, suffix)[1], right=emitted(b, alt, suffix)[1])
    if not b.scan_ms:
        python.update(before=state, after=alt)
    ref = b.witness(state, alt)
    diffs = [f"{origin}.{k}" for origin, expected in (("graph", g), ("python", python))
             for k, v in expected.items() if dump(native[k]) != dump(v)]
    actual_first = first(native["left"], native["right"])
    if len(witness) != len(ref):
        diffs.append("python.earliest")
    if len(witness) != gold["earliest"] or bool(witness) != (gold["label"] == "risk"):
        diffs.append("gold.closure")
    if actual_first != gold["earliest"]:
        diffs.append("gold.trace")
    return dict(id=row["id"], block=b.name, policy=cut, witness=witness, native_first=actual_first,
                python_first=len(ref), graph_first=len(witness), errors=diffs)


def stats(rows):
    return dict(n=len(rows), risk=sum(bool(r["witness"]) for r in rows),
                mismatches=sum(bool(r["errors"]) for r in rows),
                errors=dict(Counter(e for r in rows for e in r["errors"])),
                longest=max(r["graph_first"] for r in rows))


def run(out, initial=False):
    base = BASE.parents[1] / "91-initial/capture" if initial else BASE
    info = read(base / "toolchain.json")
    expected = sources()
    if initial:
        expected["driver.c"] = "01e133582e9fdd70b8ffc1b1b535b6b4d15039d4fe0ded9afb16a49e3796d696"
    if info["revision"] != REV or info["sources"] != expected:
        raise ValueError("Native sources changed")
    for name, value in read(base / "digests.json").items():
        if digest(base / name) != value:
            raise ValueError("Native observations changed")
    graphs = load_graphs(base)
    cases = archive("data/micro")
    gold = {r["id"]: r for r in archive("gold/labels")}
    trace = read_rows(base / "traces.jsonl.gz")
    if [r["id"] for r in trace] != [r["id"] for r in cases]:
        raise ValueError("Trace alignment failed")
    rows = [compare(r, t, graphs[config(r)], gold[r["id"]]) for r, t in zip(cases, trace)]
    jsonl(out / "rows.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", (r for r in rows if r["errors"]))
    return dict(overall=stats(rows), block={k: stats(rs) for k, rs in grouped(rows, lambda r: r["block"]).items()})


if __name__ == "__main__":
    import sys
    original = "--initial" in sys.argv
    if original:
        sys.argv.remove("--initial")
    command(lambda out: run(out, original), __doc__)
