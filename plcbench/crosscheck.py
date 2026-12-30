"""Post-run checks. The policy never sees transition tables or hidden histories."""
from functools import lru_cache
from zipfile import ZipFile
import csv
import io
import json

from .logic import equal
from .workspace import ARCHIVE


@lru_cache(maxsize=1)
def tables():
    with ZipFile(ARCHIVE) as z:
        data = z.read("PLChange-Bench-v1/archive/PLChange-Exp4.zip")
    with ZipFile(io.BytesIO(data)) as z:
        pairs = json.loads(z.read("PLChange/pairs.json"))
        rows = csv.reader(io.StringIO(z.read("PLChange/table.csv").decode()))
        next(rows)
        table = {(i, j, s, u): v for i, j, s, u, v in (map(int, row) for row in rows)}
    return pairs, table


def backend(key, job, split):
    """Use archived compiler transitions, or separate Boolean equations for new fixtures."""
    if split == "package":
        return None
    if split == "fixture":
        def scan(side, state, value):
            a, b, c = (bool(value & bit) for bit in (1, 2, 4))
            if key == "two-tick-history":
                current = a and "Z" in state
                bits = {"X": ("M" if side else "Y") in state, "Z": a, "Y": current}
                if side:
                    bits["M"] = current
                    bits["Y"] = a  # Y reads the just-written Z in NEW.
            elif key == "two-buffers":
                bits = {"X": "P" in state, "Y": "Q" in state, "R": c,
                        "M": a and (not side or c), "N": b and (not side or c),
                        "P": "M" in state and (side or "R" in state),
                        "Q": "N" in state and (side or "R" in state)}
            elif key == "parity-cache":
                bits = {"M": a, "N": b, "X": ("P" in state if side else
                                                ("M" in state) != ("N" in state))}
                if side:
                    bits["P"] = a != b
            else:
                raise ValueError("Unrecognized fixture")
            return frozenset(k for k, v in bits.items() if v)
        return scan

    pairs, table = tables()
    for p in pairs:
        if (p["I"], p["O"]) != (job["I"], job["O"]):
            continue
        for start in (0, 1):
            code = [p["old"], p["new"]]
            if [code[start], code[1 - start]] != [job["old"], job["new"]]:
                continue

            def transition(side, state, value):
                j = start ^ side
                bits = p["O"] + p["locals"][j]
                index = sum(1 << i for i, k in enumerate(bits) if k in state)
                result = table[p["id"], j, index, value]
                return frozenset(k for i, k in enumerate(bits) if result & (1 << i))
            return transition
    raise ValueError(f"No compiled reference for {key}")


def validate_trace(row, job):
    scan = backend(row["id"], job, row["split"])
    if scan is None:
        return 0
    for call in row["trace"]:
        x = y = frozenset()
        for v in call["prefix"]:
            x, y = scan(0, x, v), scan(1, y, v)
        for v in call["suffix"]:
            x, y = scan(1, x, v), scan(1, y, v)
        out = {k: [int(k in x), int(k in y)] for k in job["O"] if k in x ^ y}
        actual = dict(switched=sorted(x), reference=sorted(y), delta=sorted(x ^ y), outputs=out)
        if not equal(actual, call["observation"]):
            raise ValueError(f"Secondary simulator mismatch on {row['id']}")
    return len(row["trace"])
