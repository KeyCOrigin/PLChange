"""Score elapsed-time, onset and fixed-rate predictions against recorded native runs."""
from ..core.data import read
from ..native.clocks import CLOCK, cases
from ..native.graph import BASE, config, first, load_graphs
from .blocks import Block
from .common import command, digest, grouped, jsonl, read_rows
from .exp91 import emitted


def expected(row, gate=True):
    # Only for these sustained TON/TOF holds. The copy starts idle on the first post-cut scan.
    times, pt, cut = row["times"], row["pt_ms"], len(row["prefix"])

    def ready(i, start):
        return (i > start or not gate) and times[i] - times[start] >= pt

    if row["block"] == "TON":
        original = [ready(i, 0) for i in range(len(times))]
        copy = [ready(i, cut) for i in range(cut, len(times))]
    else:
        original = [True] + [not ready(i, 1) for i in range(1, len(times))]
        copy = [False] * (len(times) - cut)
    return tuple("".join("1" if bit else "0" for bit in seq)
                 for seq in (original[:cut], original[cut:], copy))


def measure(row, native, graphs):
    if row["id"] != native["id"]:
        raise ValueError("Mismatched scan sequence")
    prefix, suffix = row["prefix"], row["suffix"]
    b = Block.from_row(row)
    s, q = emitted(b, b.initial, prefix)
    fixed = (q, emitted(b, s, suffix)[1], emitted(b, b.initial, suffix)[1])
    if config(row) in graphs:
        raw = graphs[config(row)].trace(prefix, "reset", suffix)
        if fixed != (raw["q"], raw["left"], raw["right"]):
            raise ValueError("Fixed-period graph mismatch")
    actual = native["q"], native["left"], native["right"]
    ref_first, observed = first(*fixed[1:]), first(*actual[1:])
    predictions = dict(fixed=fixed, elapsed=expected(row), ungated=expected(row, False))
    return dict(row, actual=actual, predictions=predictions, ref_first=ref_first, observed=observed,
                errors=[k for k, v in predictions.items() if v != actual],
                shifted=bool(ref_first and observed and ref_first != observed),
                appeared=bool(observed and not ref_first), vanished=bool(ref_first and not observed))


def stats(rows):
    return dict(n=len(rows), **{m: sum(m in r["errors"] for r in rows) for m in ("fixed", "elapsed", "ungated")},
                **{m: sum(r[m] for r in rows) for m in ("appeared", "vanished", "shifted")})


def run(out):
    source = CLOCK / "capture"
    if read(source / "toolchain.json") != read(BASE / "toolchain.json"):
        raise ValueError("Different native toolchains")
    for name, value in read(source / "digests.json").items():
        if digest(source / name) != value:
            raise ValueError("Clock capture changed")
    graphs = load_graphs()
    native = read_rows(source / "native.jsonl.gz")
    rows = [measure(r, t, graphs) for r, t in zip(cases(), native, strict=True)]
    jsonl(out / "results.jsonl.gz", rows)
    jsonl(out / "failures.jsonl.gz", (r for r in rows if r["errors"]))
    bucket = lambda r: "fixed" if not r["delta"] else "one_ms" if abs(r["delta"]) == 1 else "quarter"
    return dict(overall=stats(rows), groups=len({r["group"] for r in rows}),
                affected_groups=len({r["group"] for r in rows if "fixed" in r["errors"]}),
                skew={k: stats(v) for k, v in grouped(rows, bucket).items()},
                block={k: stats(v) for k, v in grouped(rows, lambda r: r["block"]).items()},
                by_pt={k: stats(v) for k, v in grouped(rows, lambda r: r["pt_ms"]).items()})


if __name__ == "__main__":
    command(run, __doc__)
