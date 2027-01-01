"""Prepare incomplete offline incidents from archived one-millisecond attribution swaps."""
from itertools import product

from ..audit.common import command, jsonl, read_rows
from ..audit.exp97 import check_native
from ..audit.exp104 import BASE
from ..core.data import ROOT, sha
from ..native.networks import networks
from ..networks.native import st_expr

CASES = ROOT / "evidence/105-missing-time"
GRAMMAR = ("01", "01", "12345678")
INSTRUCTION = "Propose one falsifiable explanation. Output exactly three consecutive digits."


def observations():
    check_native(BASE / "result")
    records = read_rows(BASE / "result/swaps.jsonl.gz")
    for r in records:
        order = sorted(range(2), key=lambda i: r["times"][i][r["position"]])
        yield dict(key=r["key"], case=r["key"]+"-"+r["base"], cut=r["cut"],
                   position=r["position"], times=[r["times"][i] for i in order], signals=r["signals"])


def problem(row, net, time_order, mask_order):
    lines = []
    for i, (kind, pt, expr) in enumerate(net["blocks"]):
        wire = st_expr(expr, net["ports"])
        lines.append(f"stage{i} = {kind.upper()}(input={wire}" + (f", PT={pt}ms" if pt else "") + ")")
    clocks = list(map(str, row["times"][0]))
    pos = row["position"]
    clocks[pos] = "?"
    choices = [row["times"][i][pos] for i in time_order]
    if net["ports"] != 1 or row["cut"] != 8:
        raise ValueError("Unexpected observation width")
    return "\n".join(lines + [
        "After an update stage1.Q differed from its unchanged copy at least once in scans 8..15.",
        "Both start cold, process stage0 before stage1, and see identical inputs and times.",
        "The update reset exactly one stage just before scan 8. Which stage was not logged.",
        "Scans 0..15, bitIn0 values: " + "".join(map(str, row["signals"])),
        "Scan timestamps (ms): " + " ".join(clocks),
        "One timestamp is missing. Suggest a compatible testable hypothesis.",
        f"Digit 1: time for ? (0={choices[0]}ms or 1={choices[1]}ms).",
        f"Digit 2: reset (0=stage{mask_order[0]} or 1=stage{mask_order[1]}).",
        "Digit 3: predicted first different step of stage1.Q (scan 8 is step 1, scan 15 is step 8).",
        "Return three digits."])


def plan(out):
    _, nets = networks()
    records = list(observations())
    prompts, items = {}, []
    for r in records:
        for t, m in product((0, 1), repeat=2):
            time_order, mask_order = [t, 1-t], [m, 1-m]
            text = problem(r, nets[r["key"]], time_order, mask_order)
            pid = sha(text.encode())
            prompts[pid] = text
            items.append(dict(case=r["case"], key=pid, time_order=time_order, mask_order=mask_order))
    jsonl(out / "prompts.jsonl.gz", (dict(key=k, text=v) for k, v in sorted(prompts.items())))
    jsonl(out / "index.jsonl.gz", items)
    jsonl(out / "observations.jsonl.gz", records)
    return dict(pairs=len(records), structures=len({r["key"] for r in records}),
                prompts=len(prompts), variants=len(items), fields=GRAMMAR, system=INSTRUCTION)


def decode(item, codes):
    chosen, seen = [], set()
    for code in codes:
        if len(code) != 3 or any(d not in legal for d, legal in zip(code, GRAMMAR)):
            raise ValueError("Invalid hypothesis")
        a, b, predicted = map(int, code)
        if (a, b) not in seen:
            chosen.append(dict(code=code, time=item["time_order"][a],
                               stage=item["mask_order"][b], first=predicted))
            seen.add((a, b))
        if len(chosen) == 2:
            break
    return chosen


if __name__ == "__main__":
    command(plan, __doc__)
