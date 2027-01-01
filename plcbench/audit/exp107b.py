"""Cross-check history length by explicit enumeration of possible recorded bit errors."""
from collections import Counter

from ..core.data import ROOT
from ..verification.reset_history import minimum
from .common import command, grouped, jsonl, read_rows
from .exp97 import check_native
from .exp102 import BASE


def reports(rows, start, errors, extra=None):
    seen = set()
    for row in rows:
        word = "".join(format(int(d), "02b") for d in row[start:])
        if extra is not None:
            stage, i = extra[1:].split("@")
            word += str((int(row[int(i)]) >> int(stage)) & 1)
        seen.add(word)
        if errors:
            for j, bit in enumerate(word):
                seen.add(word[:j]+str(1-int(bit))+word[j+1:])
    return seen


def replay(rows):
    left, right = [[r["paths"][k+1] for r in rows if r["first"][k]] for k in (0, 1)]
    cut = rows[0]["cut"]
    result = minimum(left, right, cut)
    for errors, name in enumerate(("clean", "one_error")):
        for i, rec in enumerate(result["curve"]):
            separated = reports(left, cut-i, errors).isdisjoint(reports(right, cut-i, errors))
            if separated != (rec["distance"] > 2*errors):
                raise ValueError("Wrong minimum distance result")
        if result[name]["required_scans"] != 0:
            for i in range(cut):
                for k in range(2):
                    bit = f"q{k}@{i}"
                    a, b = (reports(xs, cut, errors, bit) for xs in (left, right))
                    if a.isdisjoint(b) != (bit in result[name]["single_extra_bits"]):
                        raise ValueError("Wrong extra bit")
    return dict(key=rows[0]["key"], base=rows[0]["base"], result=result,
                inputs=dict(left=sorted(set(left)), right=sorted(set(right)), cut=cut))


def run(out):
    prev = ROOT/"evidence/107-readings"
    check_native(prev)
    check_native(BASE/"result")
    pending = [r for r in read_rows(prev/"groups.jsonl.gz") if r["status"] == "unresolved"]
    groups = grouped(read_rows(BASE/"result/results.jsonl.gz"), lambda r: (r["key"], r["base"]))
    rows = [replay(groups[r["key"], r["base"]]) for r in pending]
    jsonl(out / "history.jsonl.gz", rows)
    jsonl(out / "remaining.jsonl.gz", (r for r in rows if r["result"]["one_error"]["required_scans"] is None))
    example, = [r for r in rows if r["result"]["clean"]["required_scans"] != 0]
    jsonl(out / "example.jsonl", [example["inputs"]])
    summary = dict(groups=len(rows))
    for name in ("clean", "one_error"):
        ds = [r["result"][name] for r in rows]
        summary[name] = dict(depths=dict(Counter(str(r["required_scans"]) for r in ds)),
                             single_suffices=sum(bool(r["single_extra_bits"]) for r in ds))
    return summary


if __name__ == "__main__":
    command(run, __doc__)
